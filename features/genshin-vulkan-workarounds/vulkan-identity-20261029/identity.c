// App-scoped experimental identity layer. No features, limits or commands are changed.
#include <vulkan/vk_layer.h>
#include <android/log.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define NAME "VK_LAYER_LOCAL_genshin_identity"
#define APP "com.miHoYo.ys.bilibili"
#define EXPORT __attribute__((visibility("default")))

typedef struct Instance {
    void *key;
    VkInstance handle;
    PFN_vkGetInstanceProcAddr gipa;
    PFN_GetPhysicalDeviceProcAddr pgpa;
    PFN_vkGetPhysicalDeviceProperties properties;
    PFN_vkGetPhysicalDeviceProperties2 properties2;
    PFN_vkGetPhysicalDeviceProperties2KHR properties2khr;
    PFN_vkDestroyInstance destroy;
    bool spoof;
    struct Instance *next;
} Instance;
typedef struct Device {
    void *key;
    PFN_vkGetDeviceProcAddr gdpa;
    PFN_vkDestroyDevice destroy;
    struct Device *next;
} Device;
static pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;
static Instance *instances;
static Device *devices;

static void *key(const void *handle) { return *(void *const *)handle; }
static Instance instance_for(const void *handle) {
    Instance result = {0};
    pthread_mutex_lock(&mutex);
    for (Instance *i = instances; i; i = i->next)
        if (i->key == key(handle)) { result = *i; break; }
    pthread_mutex_unlock(&mutex);
    return result;
}
static Device device_for(VkDevice handle) {
    Device result = {0};
    pthread_mutex_lock(&mutex);
    for (Device *d = devices; d; d = d->next)
        if (d->key == key(handle)) { result = *d; break; }
    pthread_mutex_unlock(&mutex);
    return result;
}
static bool is_target(void) {
    char cmd[256] = {0};
    FILE *f = fopen("/proc/self/cmdline", "r");
    if (!f) return false;
    size_t n = fread(cmd, 1, sizeof(cmd) - 1, f);
    fclose(f);
    return n >= strlen(APP) && !strncmp(cmd, APP, strlen(APP)) &&
        (cmd[strlen(APP)] == 0 || cmd[strlen(APP)] == ':');
}
static void identity(VkPhysicalDeviceProperties *p, const char *entry) {
    __android_log_print(ANDROID_LOG_INFO, "GenshinVkIdentity",
        "%s: %s vendor=%04x device=%08x -> Mali-G710 vendor=13b5 device=a8620004 driver=54.1.0; capabilities/UUIDs unchanged",
        entry, p->deviceName, p->vendorID, p->deviceID);
    p->vendorID = 0x13b5;
    p->deviceID = 0xa8620004;
    p->deviceType = VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU;
    p->driverVersion = VK_MAKE_VERSION(54, 1, 0);
    memset(p->deviceName, 0, sizeof(p->deviceName));
    strcpy(p->deviceName, "Mali-G710");
}
// A synthetic r54p1 identity profile, not a complete emulation of a Pixel driver.
static void driver_identity(VkDriverId *id, char *name, char *info) {
    *id = VK_DRIVER_ID_ARM_PROPRIETARY;
    memset(name, 0, VK_MAX_DRIVER_NAME_SIZE);
    memset(info, 0, VK_MAX_DRIVER_INFO_SIZE);
    strcpy(name, "Mali-G710");
    strcpy(info, "v1.r54p1");
    __android_log_print(ANDROID_LOG_INFO, "GenshinVkIdentity",
                        "driver properties -> ARM_PROPRIETARY, Mali-G710, v1.r54p1");
}
static void extended_identity(VkPhysicalDeviceProperties2 *p, const char *entry) {
    identity(&p->properties, entry);
    for (VkBaseOutStructure *s = p->pNext; s; s = s->pNext) {
        if (s->sType == VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DRIVER_PROPERTIES) {
            VkPhysicalDeviceDriverProperties *d = (void *)s;
            driver_identity(&d->driverID, d->driverName, d->driverInfo);
        } else if (s->sType == VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_PROPERTIES) {
            VkPhysicalDeviceVulkan12Properties *d = (void *)s;
            driver_identity(&d->driverID, d->driverName, d->driverInfo);
        }
    }
}
static VKAPI_ATTR void VKAPI_CALL properties(VkPhysicalDevice pd, VkPhysicalDeviceProperties *p) {
    Instance i = instance_for(pd);
    i.properties(pd, p);
    if (i.spoof) identity(p, "vkGetPhysicalDeviceProperties");
}
static VKAPI_ATTR void VKAPI_CALL properties2(VkPhysicalDevice pd, VkPhysicalDeviceProperties2 *p) {
    Instance i = instance_for(pd);
    i.properties2(pd, p);
    if (i.spoof) extended_identity(p, "vkGetPhysicalDeviceProperties2");
}
static VKAPI_ATTR void VKAPI_CALL properties2khr(VkPhysicalDevice pd, VkPhysicalDeviceProperties2 *p) {
    Instance i = instance_for(pd);
    i.properties2khr(pd, p);
    if (i.spoof) extended_identity(p, "vkGetPhysicalDeviceProperties2KHR");
}
static VKAPI_ATTR VkResult VKAPI_CALL create_instance(const VkInstanceCreateInfo *ci,
        const VkAllocationCallbacks *a, VkInstance *out) {
    VkLayerInstanceCreateInfo *link = (void *)ci->pNext;
    while (link && !(link->sType == VK_STRUCTURE_TYPE_LOADER_INSTANCE_CREATE_INFO && link->function == VK_LAYER_LINK_INFO))
        link = (void *)link->pNext;
    if (!link || !link->u.pLayerInfo) return VK_ERROR_INITIALIZATION_FAILED;
    Instance *i = calloc(1, sizeof(*i));
    if (!i) return VK_ERROR_OUT_OF_HOST_MEMORY;
    i->gipa = link->u.pLayerInfo->pfnNextGetInstanceProcAddr;
    i->pgpa = link->u.pLayerInfo->pfnNextGetPhysicalDeviceProcAddr;
    PFN_vkCreateInstance next = (PFN_vkCreateInstance)i->gipa(VK_NULL_HANDLE, "vkCreateInstance");
    link->u.pLayerInfo = link->u.pLayerInfo->pNext;
    VkResult r = next(ci, a, out);
    if (r != VK_SUCCESS) { free(i); return r; }
    i->handle = *out;
    i->key = key(*out);
    i->properties = (PFN_vkGetPhysicalDeviceProperties)i->gipa(*out, "vkGetPhysicalDeviceProperties");
    i->properties2 = (PFN_vkGetPhysicalDeviceProperties2)i->gipa(*out, "vkGetPhysicalDeviceProperties2");
    i->properties2khr = (PFN_vkGetPhysicalDeviceProperties2KHR)i->gipa(*out, "vkGetPhysicalDeviceProperties2KHR");
    i->destroy = (PFN_vkDestroyInstance)i->gipa(*out, "vkDestroyInstance");
    i->spoof = is_target();
    pthread_mutex_lock(&mutex);
    i->next = instances; instances = i;
    pthread_mutex_unlock(&mutex);
    __android_log_print(ANDROID_LOG_INFO, "GenshinVkIdentity", "instance created, spoof=%d", i->spoof);
    return r;
}
static VKAPI_ATTR void VKAPI_CALL destroy_instance(VkInstance h, const VkAllocationCallbacks *a) {
    Instance i = instance_for(h);
    pthread_mutex_lock(&mutex);
    for (Instance **p = &instances; *p; p = &(*p)->next) {
        if ((*p)->key == i.key) { Instance *old = *p; *p = old->next; free(old); break; }
    }
    pthread_mutex_unlock(&mutex);
    i.destroy(h, a);
}
static VKAPI_ATTR VkResult VKAPI_CALL create_device(VkPhysicalDevice pd,
        const VkDeviceCreateInfo *ci, const VkAllocationCallbacks *a, VkDevice *out) {
    Instance i = instance_for(pd);
    VkLayerDeviceCreateInfo *link = (void *)ci->pNext;
    while (link && !(link->sType == VK_STRUCTURE_TYPE_LOADER_DEVICE_CREATE_INFO && link->function == VK_LAYER_LINK_INFO))
        link = (void *)link->pNext;
    if (!link || !link->u.pLayerInfo) return VK_ERROR_INITIALIZATION_FAILED;
    Device *d = calloc(1, sizeof(*d));
    if (!d) return VK_ERROR_OUT_OF_HOST_MEMORY;
    d->gdpa = link->u.pLayerInfo->pfnNextGetDeviceProcAddr;
    PFN_vkCreateDevice next = (PFN_vkCreateDevice)link->u.pLayerInfo->pfnNextGetInstanceProcAddr(i.handle, "vkCreateDevice");
    link->u.pLayerInfo = link->u.pLayerInfo->pNext;
    VkResult r = next(pd, ci, a, out);
    if (r != VK_SUCCESS) { free(d); return r; }
    d->key = key(*out);
    d->destroy = (PFN_vkDestroyDevice)d->gdpa(*out, "vkDestroyDevice");
    pthread_mutex_lock(&mutex);
    d->next = devices; devices = d;
    pthread_mutex_unlock(&mutex);
    __android_log_print(ANDROID_LOG_INFO, "GenshinVkIdentity", "device created through original driver, spoof=%d", i.spoof);
    return r;
}
static VKAPI_ATTR void VKAPI_CALL destroy_device(VkDevice h, const VkAllocationCallbacks *a) {
    Device d = device_for(h);
    pthread_mutex_lock(&mutex);
    for (Device **p = &devices; *p; p = &(*p)->next) {
        if ((*p)->key == d.key) { Device *old = *p; *p = old->next; free(old); break; }
    }
    pthread_mutex_unlock(&mutex);
    d.destroy(h, a);
}
EXPORT VKAPI_ATTR VkResult VKAPI_CALL vkEnumerateInstanceLayerProperties(uint32_t *n, VkLayerProperties *p) {
    if (!p) { *n = 1; return VK_SUCCESS; }
    if (!*n) return VK_INCOMPLETE;
    *n = 1;
    memset(p, 0, sizeof(*p));
    strcpy(p->layerName, NAME);
    strcpy(p->description, "App-scoped Mali-G710 identity experiment");
    p->specVersion = VK_API_VERSION_1_3;
    p->implementationVersion = 1;
    return VK_SUCCESS;
}
EXPORT VKAPI_ATTR VkResult VKAPI_CALL vkEnumerateDeviceLayerProperties(VkPhysicalDevice pd, uint32_t *n, VkLayerProperties *p) {
    (void)pd; return vkEnumerateInstanceLayerProperties(n, p);
}
EXPORT VKAPI_ATTR VkResult VKAPI_CALL vkEnumerateInstanceExtensionProperties(const char *name, uint32_t *n, VkExtensionProperties *p) {
    (void)p;
    if (name && strcmp(name, NAME)) return VK_ERROR_LAYER_NOT_PRESENT;
    *n = 0; return VK_SUCCESS;
}
EXPORT VKAPI_ATTR VkResult VKAPI_CALL vkEnumerateDeviceExtensionProperties(VkPhysicalDevice pd, const char *name, uint32_t *n, VkExtensionProperties *p) {
    if (name && !strcmp(name, NAME)) { *n = 0; return VK_SUCCESS; }
    Instance i = instance_for(pd);
    PFN_vkEnumerateDeviceExtensionProperties next = (PFN_vkEnumerateDeviceExtensionProperties)i.gipa(i.handle, "vkEnumerateDeviceExtensionProperties");
    return next(pd, name, n, p);
}
EXPORT VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL vkGetDeviceProcAddr(VkDevice h, const char *name) {
    if (!strcmp(name, "vkGetDeviceProcAddr")) return (PFN_vkVoidFunction)vkGetDeviceProcAddr;
    if (!strcmp(name, "vkDestroyDevice")) return (PFN_vkVoidFunction)destroy_device;
    if (!h) return NULL;
    Device d = device_for(h);
    return d.gdpa ? d.gdpa(h, name) : NULL;
}
EXPORT VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL vkGetInstanceProcAddr(VkInstance h, const char *name) {
#define MATCH(n, f) if (!strcmp(name, n)) return (PFN_vkVoidFunction)f
    MATCH("vkGetInstanceProcAddr", vkGetInstanceProcAddr);
    MATCH("vkGetDeviceProcAddr", vkGetDeviceProcAddr);
    MATCH("vkCreateInstance", create_instance);
    MATCH("vkEnumerateInstanceLayerProperties", vkEnumerateInstanceLayerProperties);
    MATCH("vkEnumerateInstanceExtensionProperties", vkEnumerateInstanceExtensionProperties);
    if (!h) return NULL;
    MATCH("vkDestroyInstance", destroy_instance);
    MATCH("vkCreateDevice", create_device);
    MATCH("vkDestroyDevice", destroy_device);
    MATCH("vkGetPhysicalDeviceProperties", properties);
    MATCH("vkEnumerateDeviceLayerProperties", vkEnumerateDeviceLayerProperties);
    MATCH("vkEnumerateDeviceExtensionProperties", vkEnumerateDeviceExtensionProperties);
    Instance i = instance_for(h);
    if (i.properties2) { MATCH("vkGetPhysicalDeviceProperties2", properties2); }
    if (i.properties2khr) { MATCH("vkGetPhysicalDeviceProperties2KHR", properties2khr); }
    return i.gipa ? i.gipa(h, name) : NULL;
#undef MATCH
}
static VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL physical_proc(VkInstance h, const char *name) {
    Instance i = instance_for(h);
    if (!strcmp(name, "vkGetPhysicalDeviceProperties")) return (PFN_vkVoidFunction)properties;
    if (!strcmp(name, "vkGetPhysicalDeviceProperties2") && i.properties2) return (PFN_vkVoidFunction)properties2;
    if (!strcmp(name, "vkGetPhysicalDeviceProperties2KHR") && i.properties2khr) return (PFN_vkVoidFunction)properties2khr;
    return i.pgpa ? i.pgpa(h, name) : NULL;
}
EXPORT VKAPI_ATTR VkResult VKAPI_CALL vkNegotiateLoaderLayerInterfaceVersion(VkNegotiateLayerInterface *v) {
    if (v->loaderLayerInterfaceVersion < 2) return VK_ERROR_INITIALIZATION_FAILED;
    v->loaderLayerInterfaceVersion = 2;
    v->pfnGetInstanceProcAddr = vkGetInstanceProcAddr;
    v->pfnGetDeviceProcAddr = vkGetDeviceProcAddr;
    v->pfnGetPhysicalDeviceProcAddr = physical_proc;
    return VK_SUCCESS;
}
