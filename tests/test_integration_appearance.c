#include <assert.h>
#include <stdlib.h>
#include <string.h>
#include "remote/remote_state.h"
#include "remote/remote_fb.h"
#include "remote/remote_ui.h"
#include "remote/remote_config.h"
int main(void) {
    g_fb_mem = calloc(1, FB_SIZE); g_fb_size = FB_SIZE; g_rf_fd = -1;
    theme_load("classic");
    for (int size = 1; size <= 3; size++) {
        static const int heights[] = {0, 13, 19, 23};
        g_list_text_size = size;
        assert(fb_list_font()->height == heights[size]);
        assert(ui_list_row_h() >= fb_list_font()->height + 19);
        assert(ui_screen_btn_row_h() >= fb_list_font()->height + 25);
    }
    for (int theme = 0; theme < 12; theme++) {
        theme_load("classic");
        for (int size = 1; size < 4; size++) { g_list_text_size = size; assert(fb_list_font()->height > 0); }
    }
    g_settings_subview = SETTINGS_VIEW_DISPLAY;
    execute_settings_action(8); assert(g_settings_subview == SETTINGS_VIEW_TEXT);
    g_list_text_size = 0; g_list_text_color = 0;
    execute_settings_action(1); execute_settings_action(2);
    g_list_text_size = 0; g_list_text_color = 0;
    load_settings_conf(); assert(g_list_text_size == 1 && g_list_text_color == 1);
    assert(fb_list_color(false) == 0xffff);
    for (int lang = 0; lang < REMOTE_LANG_COUNT; lang++) {
        g_language = lang;
        for (int size = 0; size < 4; size++) for (int color = 0; color < 9; color++) {
            g_list_text_size = size; g_list_text_color = color;
            assert(strlen(fb_list_size_label()) > 0 && strlen(fb_list_color_label()) > 0);
            render_settings_screen();
        }
    }
    execute_settings_action(3); assert(g_list_text_size == 0 && g_list_text_color == 0);
    execute_settings_action(4); assert(g_settings_subview == SETTINGS_VIEW_DISPLAY && g_selected_sub_item == 8);
    puts("PASS: theme-based list sizes/colors, reload lifecycle, translated settings, persistence, reset and back");
    free(g_fb_mem);
}
