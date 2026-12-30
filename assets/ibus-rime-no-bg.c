/* Replace ibus-rime's hard-coded preedit/candidate colours with colours from
 * the active Omarchy theme so the composition stays readable on both light
 * and dark candidate cards.
 *
 * ibus-rime 1.6.1 hard-codes (see rime_settings.h):
 *   RIME_COLOR_LIGHT  0xd4d4d4  preedit/aux background
 *   RIME_COLOR_DARK   0x606060  candidate comment foreground
 *   RIME_COLOR_BLACK  0x000000  preedit/aux foreground (on the light bg)
 *
 * The theme generator (assets/update-ibus-theme.py) writes:
 *   $HOME/.local/share/themes/Omarchy-IBus/preedit-bg  card background hex
 *   $HOME/.local/share/themes/Omarchy-IBus/preedit-fg  readable text hex
 * The engine binary only replaces the exact constants above, so the selected
 * candidate highlight (set elsewhere) is left untouched.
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
typedef gpointer (*attr_foreground_new_fn)(guint color,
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

static guint read_hex_file(const char *filename, guint fallback) {
    const char *home = getenv("HOME");
    char path[1024];
    char buf[32];
    unsigned long value = 0;
    FILE *f = NULL;

    if (!home)
        return fallback;
    if (snprintf(path, sizeof(path),
                 "%s/.local/share/themes/Omarchy-IBus/%s",
                 home, filename) >= (int)sizeof(path))
        return fallback;
    f = fopen(path, "r");
    if (!f)
        return fallback;
    if (fgets(buf, sizeof(buf), f)) {
        char *end = NULL;
        if (buf[0] == '#')
            value = strtoul(buf + 1, &end, 16);
        else
            value = strtoul(buf, &end, 16);
        if (!end || end == buf || value > 0xffffff)
            value = fallback;
    } else {
        value = fallback;
    }
    fclose(f);
    return (guint)value;
}

static guint theme_candidate_text_color(void) {
    return read_hex_file("candidate-fg", 0x00000000);
}

gpointer ibus_attr_background_new(guint color,
                                  guint start_index,
                                  guint end_index) {
    static attr_background_new_fn real = 0;
    if (!real)
        real = (attr_background_new_fn)dlsym(RTLD_NEXT,
                                             "ibus_attr_background_new");
    if (is_rime_engine() && color == 0x00d4d4d4)
        color = read_hex_file("preedit-bg", 0x00fafbfc);
    return real(color, start_index, end_index);
}

gpointer ibus_attr_foreground_new(guint color,
                                  guint start_index,
                                  guint end_index) {
    static attr_foreground_new_fn real = 0;
    if (!real)
        real = (attr_foreground_new_fn)dlsym(RTLD_NEXT,
                                             "ibus_attr_foreground_new");
    if (is_rime_engine() &&
        (color == 0x00000000 || color == 0x00606060)) {
        if (color == 0x00000000)
            color = read_hex_file("preedit-fg", 0x00000000);
        else
            color = theme_candidate_text_color();
    }
    return real(color, start_index, end_index);
}
