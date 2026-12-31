/* Aggressive low-latency setting for the IBus GTK3 Wayland candidate panel.
 *
 * ibus-ui-gtk3 uses cancellable 100 ms timers for preedit, lookup-table and
 * panel updates (ui/gtk3/candidatepanel.vala). This shim clamps 100 ms
 * g_timeout_add_full() timers in ibus-ui-gtk3 to 5 ms for maximum
 * responsiveness. Fast updates can expose intermediate states and cause
 * flicker when a composition is immediately cleared; use 100 ms instead in
 * PANEL_WAYLAND_DEBOUNCE_MS if stability is preferred. Do not delay GTK
 * show/hide calls: IBus pairs those with Wayland surface registration.
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <string.h>
#include <sys/prctl.h>

typedef unsigned int guint;
typedef int gint;
typedef void *gpointer;
typedef void (*GDestroyNotify)(gpointer);
typedef int (*GSourceFunc)(gpointer);

typedef guint (*timeout_add_full_fn)(gint priority,
                                     guint interval,
                                     GSourceFunc function,
                                     gpointer data,
                                     GDestroyNotify notify);

#define PANEL_WAYLAND_DEBOUNCE_MS 5

static int is_ibus_ui(void) {
    static int cached = -1;
    if (cached < 0) {
        char comm[16] = {0};
        if (prctl(PR_GET_NAME, (unsigned long)comm, 0, 0, 0) == 0)
            cached = (strcmp(comm, "ibus-ui-gtk3") == 0);
        else
            cached = 0;
    }
    return cached;
}

guint g_timeout_add_full(gint priority,
                         guint interval,
                         GSourceFunc function,
                         gpointer data,
                         GDestroyNotify notify) {
    static timeout_add_full_fn real = 0;
    if (!real)
        real = (timeout_add_full_fn)dlsym(RTLD_NEXT, "g_timeout_add_full");

    if (is_ibus_ui() && interval == 100)
        interval = PANEL_WAYLAND_DEBOUNCE_MS;
    return real ? real(priority, interval, function, data, notify) : 0;
}
