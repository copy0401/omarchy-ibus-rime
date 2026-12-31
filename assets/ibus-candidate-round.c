/* Rounded highlight for the selected IBus candidate label + compact
 * candidate columns + CSS hot reload.
 *
 * ibus-ui-gtk3 paints the focused candidate by attaching a Pango
 * BACKGROUND attribute to the candidate's Gtk.Label, which is always a
 * sharp rectangle. Intercept gtk_label_set_attributes() in ibus-ui-gtk3:
 *   - for candidate labels that carry a background attribute (the focused
 *     candidate), strip the Pango background/foreground and move the
 *     highlight to CSS via the "ibus-selected" style class; the selected
 *     text colour comes from the active light/dark selected-fg mapping
 *   - for candidate labels without a background attribute, drop the class
 *   - leave preedit / auxiliary labels untouched
 * Also intercept gtk_label_set_text() for compact margins on numbers.
 *
 * The Omarchy-IBus gtk.css theme is loaded directly through a GtkCssProvider
 * (the gtk-theme-name mechanism does not reliably apply to this panel) and
 * hot-reloaded when the file changes, without restarting IBus.
 *
 * Only affects ibus-ui-gtk3.
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <glib.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <gtk/gtk.h>
#include <pango/pango.h>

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

static const char *css_path(void) {
    static char path[1024];
    static int initialized = 0;
    if (!initialized) {
        const char *home = getenv("HOME");
        if (home && snprintf(path, sizeof(path),
                             "%s/.local/share/themes/Omarchy-IBus/"
                             "gtk-3.0/gtk.css", home) < (int)sizeof(path))
            initialized = 1;
    }
    return initialized ? path : NULL;
}

static guint32 theme_hex(const char *filename, guint32 fallback) {
    const char *home = getenv("HOME");
    char path[1024];
    char buf[32];
    unsigned long value = 0;
    FILE *f = NULL;

    if (!home ||
        snprintf(path, sizeof(path),
                 "%s/.local/share/themes/Omarchy-IBus/%s",
                 home, filename) >= (int)sizeof(path))
        return fallback;
    f = fopen(path, "r");
    if (!f)
        return fallback;
    if (fgets(buf, sizeof(buf), f)) {
        char *p = buf;
        char *end = NULL;
        while (*p == '#' || *p == ' ' || *p == '\t' || *p == '\n')
            p++;
        value = strtoul(p, &end, 16);
        if (!end || end == p || value > 0xffffff)
            value = fallback;
    } else {
        value = fallback;
    }
    fclose(f);
    return (guint32)value;
}

/* ---- CSS hot reload ------------------------------------------------
 * The theme generator rewrites gtk.css on every Omarchy theme change; the
 * provider below re-loads it and resets styles so the candidate window
 * follows the new palette without restarting IBus. */

static GtkCssProvider *css_provider = NULL;
static guint reload_debounce_id = 0;
static gint64 last_css_mtime_us = 0;
static gboolean timing_enabled = 0;

static void timing_init(void) {
    static int initialized = 0;
    if (!initialized) {
        timing_enabled = g_getenv("IBUS_RIME_DEBUG_TIMING") != NULL;
        initialized = 1;
    }
}

static void apply_css(void) {
    const char *path = css_path();
    GdkScreen *screen = gdk_screen_get_default();
    if (!path || !screen)
        return;
    if (!css_provider)
        css_provider = gtk_css_provider_new();
    gboolean ok = gtk_css_provider_load_from_path(css_provider, path, NULL);
    if (ok) {
        gtk_style_context_add_provider_for_screen(
            screen, GTK_STYLE_PROVIDER(css_provider),
            GTK_STYLE_PROVIDER_PRIORITY_APPLICATION);
    }
}

static gboolean do_reset_widgets(gpointer data) {
    (void)data;
    reload_debounce_id = 0;
    if (timing_enabled && last_css_mtime_us) {
        gint64 now = g_get_monotonic_time();
        g_message("ibus-candidate-round: hot reload %.1f ms after css mtime",
                  (now - last_css_mtime_us) / 1000.0);
        last_css_mtime_us = 0;
    }
    GdkScreen *screen = gdk_screen_get_default();
    if (screen)
        gtk_style_context_reset_widgets(screen);
    apply_css();
    if (screen) {
        GList *toplevels = gtk_window_list_toplevels();
        for (GList *l = toplevels; l; l = l->next) {
            GtkWidget *w = GTK_WIDGET(l->data);
            gtk_widget_reset_style(w);
            gtk_widget_queue_draw(w);
        }
        g_list_free(toplevels);
    }
    return G_SOURCE_REMOVE;
}

static void schedule_reset(void) {
    if (reload_debounce_id)
        g_source_remove(reload_debounce_id);
    reload_debounce_id = g_timeout_add(120, do_reset_widgets, NULL);
}

static void on_css_changed(GFileMonitor *monitor,
                           GFile *file,
                           GFile *other,
                           GFileMonitorEvent event_type,
                           gpointer user_data) {
    (void)monitor;
    (void)other;
    (void)user_data;
    if (event_type == G_FILE_MONITOR_EVENT_CHANGED ||
        event_type == G_FILE_MONITOR_EVENT_CREATED ||
        event_type == G_FILE_MONITOR_EVENT_CHANGES_DONE_HINT ||
        event_type == G_FILE_MONITOR_EVENT_RENAMED) {
        const char *name = file ? g_file_get_basename(file) : NULL;
        if (!name || strcmp(name, "gtk.css") == 0) {
            timing_init();
            if (timing_enabled)
                last_css_mtime_us = g_get_monotonic_time();
            /* Coalesce the bursts of events a rewrite produces into one
             * reload after the writer has settled. */
            schedule_reset();
        }
    }
}

static void install_css_monitor(void) {
    static int installed = 0;
    const char *path;
    if (installed || !is_ibus_ui())
        return;
    path = css_path();
    if (!path)
        return;
    apply_css();
    GFile *f = g_file_new_for_path(path);
    GFileMonitor *monitor =
        g_file_monitor_file(f, G_FILE_MONITOR_WATCH_MOVES, NULL, NULL);
    if (monitor) {
        g_signal_connect(monitor, "changed",
                         G_CALLBACK(on_css_changed), NULL);
        g_object_set_data_full(G_OBJECT(monitor), "keep-alive",
                               monitor, (GDestroyNotify)g_object_unref);
    }
    g_object_unref(f);
    installed = 1;
}

/* ---- candidate label handling --------------------------------------- */

static gboolean is_candidate_label(GtkWidget *widget) {
    GtkWidget *p = gtk_widget_get_parent(widget);
    while (p) {
        if (GTK_IS_EVENT_BOX(p))
            return TRUE;
        if (gtk_widget_get_name(p) &&
            strcmp(gtk_widget_get_name(p), "IBusCandidate") == 0)
            return FALSE;
        p = gtk_widget_get_parent(p);
    }
    return FALSE;
}

static gboolean remove_selected_color_attr(PangoAttribute *attr, gpointer data) {
    (void)data;
    return attr && attr->klass &&
           (attr->klass->type == PANGO_ATTR_BACKGROUND ||
            attr->klass->type == PANGO_ATTR_FOREGROUND);
}

static gboolean attrs_have_background(PangoAttrList *attrs) {
    GSList *list, *l;
    gboolean found = FALSE;
    if (!attrs)
        return FALSE;
    list = pango_attr_list_get_attributes(attrs);
    for (l = list; l; l = l->next) {
        PangoAttribute *a = l->data;
        if (a && a->klass && a->klass->type == PANGO_ATTR_BACKGROUND) {
            found = TRUE;
            break;
        }
    }
    g_slist_free(list);
    return found;
}

static GtkWidget *find_number_label(GtkWidget *candidate_label) {
    GtkWidget *parent = gtk_widget_get_parent(candidate_label);
    if (!parent)
        return NULL;
    if (GTK_IS_BOX(parent) &&
        gtk_orientable_get_orientation(GTK_ORIENTABLE(parent)) ==
            GTK_ORIENTATION_HORIZONTAL) {
        GList *children = gtk_container_get_children(GTK_CONTAINER(parent));
        GtkWidget *found = NULL;
        for (GList *l = children; l; l = l->next) {
            GtkWidget *child = l->data;
            if (child != candidate_label && GTK_IS_LABEL(child)) {
                found = child;
                break;
            }
        }
        g_list_free(children);
        return found;
    }
    GtkWidget *candidate_ebox = parent;
    GtkWidget *candidates_vbox = gtk_widget_get_parent(candidate_ebox);
    if (!candidates_vbox || !GTK_IS_BOX(candidates_vbox))
        return NULL;
    GtkWidget *candidates_hbox = gtk_widget_get_parent(candidates_vbox);
    if (!candidates_hbox || !GTK_IS_BOX(candidates_hbox))
        return NULL;
    int index = 0;
    GList *cv_children = gtk_container_get_children(GTK_CONTAINER(candidates_vbox));
    for (GList *l = cv_children; l; l = l->next, index++) {
        if (l->data == candidate_ebox)
            break;
    }
    g_list_free(cv_children);
    GtkWidget *labels_vbox = NULL;
    GList *h_children = gtk_container_get_children(GTK_CONTAINER(candidates_hbox));
    for (GList *l = h_children; l; l = l->next) {
        GtkWidget *child = l->data;
        if (GTK_IS_BOX(child)) {
            labels_vbox = child;
            break;
        }
    }
    g_list_free(h_children);
    if (!labels_vbox)
        return NULL;
    GtkWidget *number_label = NULL;
    int i = 0;
    GList *lv_children = gtk_container_get_children(GTK_CONTAINER(labels_vbox));
    for (GList *l = lv_children; l; l = l->next, i++) {
        if (i == index) {
            GtkWidget *eb = l->data;
            if (GTK_IS_BIN(eb))
                number_label = gtk_bin_get_child(GTK_BIN(eb));
            break;
        }
    }
    g_list_free(lv_children);
    return number_label;
}

static gboolean is_number_label(GtkWidget *label) {
    GtkWidget *parent = gtk_widget_get_parent(label);
    if (!parent)
        return FALSE;
    if (GTK_IS_BOX(parent) &&
        gtk_orientable_get_orientation(GTK_ORIENTABLE(parent)) ==
            GTK_ORIENTATION_HORIZONTAL &&
        GTK_IS_EVENT_BOX(gtk_widget_get_parent(parent))) {
        GList *children = gtk_container_get_children(GTK_CONTAINER(parent));
        guint n_labels = 0;
        GtkWidget *first_label = NULL;
        for (GList *l = children; l; l = l->next) {
            if (GTK_IS_LABEL(l->data)) {
                if (!first_label)
                    first_label = l->data;
                n_labels++;
            }
        }
        g_list_free(children);
        return n_labels == 2 && first_label == label;
    }
    if (!GTK_IS_EVENT_BOX(parent))
        return FALSE;
    GtkWidget *vbox = gtk_widget_get_parent(parent);
    if (!vbox || !GTK_IS_BOX(vbox) ||
        gtk_orientable_get_orientation(GTK_ORIENTABLE(vbox)) !=
            GTK_ORIENTATION_VERTICAL)
        return FALSE;
    GtkWidget *hbox = gtk_widget_get_parent(vbox);
    if (!hbox || !GTK_IS_BOX(hbox) ||
        gtk_orientable_get_orientation(GTK_ORIENTABLE(hbox)) !=
            GTK_ORIENTATION_HORIZONTAL)
        return FALSE;
    guint box_index = 0;
    guint i = 0;
    gboolean found = FALSE;
    GList *children = gtk_container_get_children(GTK_CONTAINER(hbox));
    for (GList *l = children; l; l = l->next) {
        if (GTK_IS_BOX(l->data)) {
            if (l->data == vbox) {
                box_index = i;
                found = TRUE;
                break;
            }
            i++;
        }
    }
    g_list_free(children);
    return found && box_index == 0;
}

static GtkWidget *selected_label = NULL;
static GtkWidget *selected_num_label = NULL;

/* Clear the highlight classes from the previously selected candidate and its
 * number label. Safe to call with either pointer NULL. */
static void clear_selected_classes(void) {
    if (selected_label) {
        GtkStyleContext *ctx = gtk_widget_get_style_context(selected_label);
        gtk_style_context_remove_class(ctx, "ibus-selected");
        selected_label = NULL;
    }
    if (selected_num_label) {
        GtkStyleContext *ctx =
            gtk_widget_get_style_context(selected_num_label);
        gtk_style_context_remove_class(ctx, "ibus-selected-num");
        selected_num_label = NULL;
    }
}

/* The panel's selected candidate carries a Pango BACKGROUND attribute, which
 * always paints a sharp rectangle. Intercept gtk_label_set_attributes():
 * strip that attribute and move the highlight to the CSS "ibus-selected"
 * class (rounded frame), with the text colour from the selected-fg mapping
 * so it follows light/dark theme switches. */
void gtk_label_set_attributes(GtkLabel *label, PangoAttrList *attrs) {
    static void (*real)(GtkLabel *, PangoAttrList *) = NULL;
    if (!real)
        real = (void (*)(GtkLabel *, PangoAttrList *))dlsym(
            RTLD_NEXT, "gtk_label_set_attributes");
    if (!real)
        return;
    if (!is_ibus_ui() || !label) {
        real(label, attrs);
        return;
    }
    install_css_monitor();

    GtkWidget *widget = GTK_WIDGET(label);
    if (!is_candidate_label(widget)) {
        real(label, attrs);
        return;
    }
    gtk_widget_set_margin_start(widget, 1);
    gtk_widget_set_margin_end(widget, 1);

    GtkStyleContext *ctx = gtk_widget_get_style_context(widget);
    gtk_style_context_add_class(ctx, "ibus-candidate");
    gboolean selected = attrs_have_background(attrs);

    if (selected) {
        if (selected_label && selected_label != widget)
            clear_selected_classes();
        selected_label = widget;

        if (!attrs)
            attrs = pango_attr_list_new();
        PangoAttrList *removed =
            pango_attr_list_filter(attrs, remove_selected_color_attr, NULL);
        if (removed)
            pango_attr_list_unref(removed);
        guint32 fg = theme_hex("selected-fg", 0x000000);
        PangoAttribute *selected_fg = pango_attr_foreground_new(
            (guint16)(((fg >> 16) & 0xff) * 0x101),
            (guint16)(((fg >> 8) & 0xff) * 0x101),
            (guint16)((fg & 0xff) * 0x101));
        selected_fg->start_index = 0;
        selected_fg->end_index = G_MAXUINT;
        pango_attr_list_insert(attrs, selected_fg);
        gtk_style_context_add_class(ctx, "ibus-selected");

        selected_num_label = find_number_label(widget);
        if (selected_num_label) {
            GtkStyleContext *num_ctx =
                gtk_widget_get_style_context(selected_num_label);
            gtk_style_context_add_class(num_ctx, "ibus-selected-num");
        }
    } else {
        if (selected_label == widget)
            clear_selected_classes();
        gtk_style_context_remove_class(ctx, "ibus-selected");
    }

    real(label, attrs);
}

/* The look-up-table window packs [state label, prev button, next button] in
 * one horizontal box; move the state label after the buttons so the paging
 * controls sit at the end. */
void gtk_box_pack_start(GtkBox *box,
                        GtkWidget *child,
                        gboolean expand,
                        gboolean fill,
                        guint padding) {
    static void (*real)(GtkBox *, GtkWidget *, gboolean, gboolean, guint) =
        NULL;
    if (!real)
        real = (void (*)(GtkBox *, GtkWidget *, gboolean, gboolean, guint))
            dlsym(RTLD_NEXT, "gtk_box_pack_start");
    if (!real)
        return;
    real(box, child, expand, fill, padding);
    if (!is_ibus_ui() || !box)
        return;
    if (gtk_orientable_get_orientation(GTK_ORIENTABLE(box)) !=
        GTK_ORIENTATION_HORIZONTAL)
        return;
    GList *children = gtk_container_get_children(GTK_CONTAINER(box));
    guint n = g_list_length(children);
    if (n == 3 && GTK_IS_LABEL(children->data) &&
        GTK_IS_BUTTON(children->next->data) &&
        GTK_IS_BUTTON(children->next->next->data)) {
        GtkWidget *state_label = children->data;
        gtk_box_reorder_child(box, state_label, 2);
    }
    g_list_free(children);
}

/* Tag number labels with "ibus-candidate-num" (and keep margins compact) as
 * the panel writes their text. */
void gtk_label_set_text(GtkLabel *label, const gchar *str) {
    static void (*real)(GtkLabel *, const gchar *) = NULL;
    if (!real)
        real = (void (*)(GtkLabel *, const gchar *))dlsym(
            RTLD_NEXT, "gtk_label_set_text");
    if (!real)
        return;
    if (is_ibus_ui() && label && is_candidate_label(GTK_WIDGET(label))) {
        GtkWidget *widget = GTK_WIDGET(label);
        gtk_widget_set_margin_start(widget, 1);
        gtk_widget_set_margin_end(widget, 1);
        if (is_number_label(widget)) {
            GtkStyleContext *ctx = gtk_widget_get_style_context(widget);
            gtk_style_context_add_class(ctx, "ibus-candidate-num");
        }
    }
    real(label, str);
}
