/* Replace ibus-rime's hard-coded 0xd4d4d4 background on the auxiliary
 * (preedit) text with the candidate card color of the active theme.
 * The card color is written to:
 *   $HOME/.local/share/themes/Omarchy-IBus/preedit-bg
 * by assets/update-ibus-theme.py. Only affects ibus-engine-rime.
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>

typedef unsigned int guint;
typedef void *gpointer;
typedef gpointer (*attr_background_new_fn)(guint color,
                                           guint start_index,
                                           guint end_index);

static int is_rime_engine(void) {
    static int cached = -1;
    if (cached < 0) {
        char comm[16] = {0};
        if (prctl(PR_GET_NAME, (unsigned long)comm, 0, 0, 0) == 0)
            cached = (strcmp(comm, "ibus-engine-rim") == 0);
        else
            cached = 0;
    }
    return cached;
}

static guint theme_card_color(void) {
    const char *home = getenv("HOME");
    char path[1024];
    char buf[32];
    unsigned long value = 0;
    FILE *f = NULL;

    if (!home)
        return 0x00fafbfc;
    if (snprintf(path, sizeof(path),
                 "%s/.local/share/themes/Omarchy-IBus/preedit-bg",
                 home) >= (int)sizeof(path))
        return 0x00fafbfc;
    f = fopen(path, "r");
    if (!f)
        return 0x00fafbfc;
    if (fgets(buf, sizeof(buf), f)) {
        char *end = NULL;
        if (buf[0] == '#')
            value = strtoul(buf + 1, &end, 16);
        else
            value = strtoul(buf, &end, 16);
        if (!end || end == buf || value > 0xffffff)
            value = 0x00fafbfc;
    } else {
        value = 0x00fafbfc;
    }
    fclose(f);
    return (guint)value;
}

gpointer ibus_attr_background_new(guint color,
                                   guint start_index,
                                   guint end_index) {
    static attr_background_new_fn real = 0;
    if (!real)
        real = (attr_background_new_fn)dlsym(RTLD_NEXT,
                                             "ibus_attr_background_new");
    if (is_rime_engine() && color == 0x00d4d4d4)
        color = theme_card_color();
    return real(color, start_index, end_index);
}
