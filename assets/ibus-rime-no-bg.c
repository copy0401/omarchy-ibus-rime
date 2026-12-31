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
 *   $HOME/.local/share/themes/Omarchy-IBus/preedit-bg   card background hex
 *   $HOME/.local/share/themes/Omarchy-IBus/preedit-fg   readable text hex
 *   $HOME/.local/share/themes/Omarchy-IBus/candidate-fg candidate text hex
 *
 * The colour files are re-read on every attribute creation, so the engine
 * picks up a regenerated theme without a restart. Only the exact hard-coded
 * constants above are replaced; the selected-candidate highlight is styled
 * by the ibus-candidate-round shim instead and stays untouched here.
 *
 * Only affects ibus-engine-rime.
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>

/* Where update-ibus-theme.py writes the active colour mappings. */
static const char *theme_dir(void) {
    static char dir[1024];
    static int initialized = 0;
    if (!initialized) {
        const char *home = getenv("HOME");
        if (home)
            snprintf(dir, sizeof(dir),
                     "%s/.local/share/themes/Omarchy-IBus", home);
        initialized = 1;
    }
    return dir[0] ? dir : NULL;
}

typedef unsigned int guint;
typedef void *gpointer;
typedef gpointer (*attr_background_new_fn)(guint color,
                                           guint start_index,
                                           guint end_index);
typedef gpointer (*attr_foreground_new_fn)(guint color,
                                           guint start_index,
                                           guint end_index);

/* The engine binary's comm is truncated to 15 chars (TASK_COMM_LEN - 1),
 * so compare "ibus-engine-rim". */
static int is_ibus_ui_rime_engine(void) {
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

/* Read one "<name>" mapping file (a bare hex colour, with or without a
 * leading '#'). Called on every attribute creation, so keep it cheap. */
static guint read_hex_file(const char *name, guint fallback) {
    char path[1024], buf[32];
    unsigned long value = fallback;
    FILE *f;
    const char *dir = theme_dir();

    if (!dir ||
        snprintf(path, sizeof(path), "%s/%s", dir, name) >= (int)sizeof(path))
        return fallback;
    f = fopen(path, "r");
    if (!f)
        return fallback;
    if (fgets(buf, sizeof(buf), f)) {
        char *end = NULL;
        value = strtoul(buf[0] == '#' ? buf + 1 : buf, &end, 16);
        if (end == buf || value > 0xffffff)
            value = fallback;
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
    if (is_ibus_ui_rime_engine() && color == 0x00d4d4d4)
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
    if (is_ibus_ui_rime_engine() &&
        (color == 0x00000000 || color == 0x00606060))
        color = read_hex_file(color == 0x00000000 ? "preedit-fg"
                                                  : "candidate-fg",
                              color);
    return real(color, start_index, end_index);
}
