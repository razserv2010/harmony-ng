#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "remote/remote_state.h"
#include "remote/remote_config.h"
#include "remote/remote_ui.h"
#include "remote/remote_fb.h"
static bool saw_label;
void __real_fb_draw_text_aa(int,int,const char*,uint16_t,const font_aa_t*);
void __wrap_fb_draw_text_aa(int x,int y,const char*s,uint16_t color,const font_aa_t*f) {
    assert(x>=0 && x+fb_text_width_aa(s,f)<=FB_WIDTH);
    assert(y>=0 && y+f->height<=FB_HEIGHT);
    if (!strcmp(s,"Touch wake only") || !strcmp(s,"נגיעה להעיר בלבד")) saw_label=true;
    __real_fb_draw_text_aa(x,y,s,color,f);
}
int main(void) {
    assert(g_touch_wake_only);
    FILE*f=fopen(SETTINGS_CONFIG_FILE,"w"); assert(f);
    fputs("touch=1\n",f);fclose(f);load_settings_conf();assert(g_touch_wake_only);
    g_settings_subview=SETTINGS_VIEW_TOUCH;
    execute_settings_action(5);assert(!g_touch_wake_only);
    g_touch_wake_only=true;load_settings_conf();assert(!g_touch_wake_only);
    execute_settings_action(5);assert(g_touch_wake_only);
    g_touch_wake_only=false;load_settings_conf();assert(g_touch_wake_only);
    f=fopen(SETTINGS_CONFIG_FILE,"w");assert(f);fputs("touch_wake_only=9\n",f);fclose(f);
    load_settings_conf();assert(g_touch_wake_only);
    g_fb_mem=calloc(1,FB_SIZE);g_fb_size=FB_SIZE;g_rf_fd=-1;g_current_view=VIEW_SETTINGS;
    for(int lang=0;lang<REMOTE_LANG_COUNT;lang++) {
        g_language=lang;g_settings_subview=SETTINGS_VIEW_TOUCH;saw_label=false;
        render_settings_screen();assert(saw_label);
    }
    free(g_fb_mem);
    puts("PASS: default on, menu toggle, persistence, invalid value, Hebrew/English menu rendering and bounds");
}
