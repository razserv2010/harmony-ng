#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "remote/remote_state.h"
#include "remote/remote_ui.h"
#include "remote/remote_fb.h"
#include "remote/remote_config.h"
static link_quality_t quality;
static int reads, percent_count, percent_left, percent_right, clock_left, battery_right;
static char expected[8];
void __wrap_read_remote_battery(void) { reads++; }
void __wrap_link_quality(uint64_t now, link_quality_t *q) { (void)now; *q=quality; }
bool __wrap_blit_png_file(int x,int y,int w,int h,const char *p) { (void)x;(void)y;(void)w;(void)h;(void)p;return false; }
void __real_fb_draw_text_aa(int,int,const char*,uint16_t,const font_aa_t*);
void __wrap_fb_draw_text_aa(int x,int y,const char*s,uint16_t c,const font_aa_t*f) {
    int w=fb_text_width_aa(s,f);
    assert(x>=0 && x+w<=FB_WIDTH && y>=0 && y+f->height<=34);
    if(strchr(s,'%')) { assert(!strcmp(s,expected));percent_count++;percent_left=x;percent_right=x+w; }
    if(strchr(s,':')) clock_left=x;
    __real_fb_draw_text_aa(x,y,s,c,f);
}
void __real_fb_draw_text(int,int,const char*,uint16_t,uint16_t,int);
void __wrap_fb_draw_text(int x,int y,const char*s,uint16_t fg,uint16_t bg,int scale) {
    assert(x>=0 && x+8*(int)strlen(s)*scale<=FB_WIDTH);
    __real_fb_draw_text(x,y,s,fg,bg,scale);
}
void __real_fb_draw_rect(int,int,int,int,uint16_t);
void __wrap_fb_draw_rect(int x,int y,int w,int h,uint16_t c) {
    assert(x>=0 && x+w<=FB_WIDTH && y>=0 && y+h<=34);
    if(w==19 && h==9) battery_right=x+21;
    __real_fb_draw_rect(x,y,w,h,c);
}
int main(int argc,char **argv) {
    assert(argc==2);g_fs_root=argv[1];
    g_fb_mem=calloc(1,FB_SIZE);g_fb_size=FB_SIZE;g_screen_on=true;g_rf_fd=-1;
    const char *themes[]={"classic","light","dark","colourful"};
    int levels[]={0,1,9,10,20,87,99,100,255};int cases=0;
    for(int theme=0;theme<4;theme++) {
        theme_load(themes[theme]);
        for(int lang=0;lang<REMOTE_LANG_COUNT;lang++) for(int state=0;state<3;state++)
        for(int usb=0;usb<2;usb++) for(int nav=0;nav<2;nav++) for(int update=0;update<2;update++)
        for(int charging=0;charging<2;charging++) for(int pct=0;pct<9;pct++) {
            g_language=lang;quality.state=state==0?LINK_OK:state==1?LINK_NO_HUB:LINK_HUB_SILENT;quality.bars=4;
            strcpy(g_battery_info.powersource,usb?"usb":"battery");g_battery_info.charging=charging;
            g_battery_info.percent=levels[pct];g_touch_enabled=!nav;g_update_config_available=update;
            header_layout_t l;header_layout(&l);
            assert(l.link_x>=HDR_GEAR_W+4);
            if(nav) assert(l.nav_x>=HDR_GEAR_W+4 && l.nav_x+l.nav_w<l.link_x);
            if(update) assert(l.update_x>=HDR_GEAR_W+4 && l.update_x+l.update_w<(nav?l.nav_x:l.link_x));
            reads=percent_count=0;percent_left=percent_right=clock_left=battery_right=-1;
            snprintf(expected,sizeof(expected),"%d%%",levels[pct]>100?100:levels[pct]);
            render_header();
            assert(reads==1 && percent_count==1);
            assert(battery_right+4<=percent_left && percent_right+4<=clock_left);
            cases++;
        }
    }
    printf("PASS: %d header combinations (4 themes, 7 languages, link warnings, USB, NAV, update, charging, 0..100%% and invalid-high level); no overlaps; one existing battery read per frame\n",cases);
    free(g_fb_mem);
}
