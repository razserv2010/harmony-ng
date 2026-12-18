#define main unused_hub_main
#include "../payload/source/rf_main.c"
#undef main
#include <assert.h>
static cJSON *cache;
static int delivered;
static char received[128];
cJSON *rf_get_devices_cache(void) { return cache; }
void rf_devices_cache_lock(void) {}
void rf_devices_cache_unlock(void) {}
void enqueue_remote_device_cmd(const char *dev, const char *cmd) {
    assert(!strcmp(dev,"18")); snprintf(received,sizeof(received),"%s",cmd); delivered++;
}
int main(int argc, char **argv) {
    assert(argc==2);
    const char *names[]={"מאור_כניסה","EntryLight","אבגדהוזחטיכלמנסעפצקרשת","Aאבגדהוזחטיכלמנסעפצקרשת","1234567890123456789😀suffix","12345678901234567890€suffix"};
    cache=cJSON_CreateObject(); cJSON *devs=cJSON_AddArrayToObject(cache,"devices");
    cJSON *dev=cJSON_CreateObject(); cJSON_AddItemToArray(devs,dev);
    cJSON_AddStringToObject(dev,"id","18"); cJSON *cmds=cJSON_AddArrayToObject(dev,"commands");
    for(int i=0;i<6;i++)cJSON_AddItemToArray(cmds,cJSON_CreateString(names[i]));
    FILE *f=fopen(argv[1],"rb"); assert(f); uint8_t payload[25];
    for(int i=0;i<6;i++) {
        assert(fread(payload,1,25,f)==25);
        enqueue_browsed_device_cmd(payload);
        assert(delivered==i+1 && !strcmp(received,names[i]));
    }
    fclose(f);
    memset(payload,0,sizeof(payload)); memcpy(payload,"18",2);
    memcpy(payload+5,"        _          ",19);
    enqueue_browsed_device_cmd(payload); assert(delivered==6);
    cJSON_Delete(cache);
    puts("PASS: unmodified Hub resolver accepts actual remote frames and dispatches full original commands; old blanked Hebrew is rejected");
}
