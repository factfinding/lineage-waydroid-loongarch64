// App-scoped post-copy buffer dependency experiment. Identity and features pass through.
#include <vulkan/vk_layer.h>
#include <android/log.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdatomic.h>
#include <sys/system_properties.h>
#include <inttypes.h>

#define NAME "VK_LAYER_LOCAL_genshin_copy_sync"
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
    bool target;
    uint32_t api_version;
    struct Instance *next;
} Instance;
typedef struct Device {
    void *key;
    PFN_vkGetDeviceProcAddr gdpa;
    PFN_vkDestroyDevice destroy;
    PFN_vkCmdCopyBuffer copy;
    PFN_vkCmdCopyBuffer2 copy2;
    PFN_vkCmdCopyBuffer2KHR copy2khr;
    PFN_vkCmdPipelineBarrier barrier;
    PFN_vkCmdPipelineBarrier2 barrier2;
    bool enabled;
    const char *barrier_name;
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
static Device device_for(const void *handle) {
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
static _Atomic uint64_t copies;
static atomic_bool logged_bones;
static void post_copy(Device d, VkCommandBuffer cb, VkBuffer dst, uint32_t regions, uint64_t first_size, const char *entry) {
    if (!d.enabled) return;
    if (d.barrier2) {
        VkBufferMemoryBarrier2 b = {
            .sType = VK_STRUCTURE_TYPE_BUFFER_MEMORY_BARRIER_2,
            .srcStageMask = VK_PIPELINE_STAGE_2_ALL_TRANSFER_BIT,
            .srcAccessMask = VK_ACCESS_2_TRANSFER_WRITE_BIT,
            .dstStageMask = VK_PIPELINE_STAGE_2_ALL_COMMANDS_BIT,
            .dstAccessMask = VK_ACCESS_2_MEMORY_READ_BIT | VK_ACCESS_2_MEMORY_WRITE_BIT,
            .srcQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED,
            .dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED,
            .buffer = dst, .offset = 0, .size = VK_WHOLE_SIZE
        };
        VkDependencyInfo dep = {.sType = VK_STRUCTURE_TYPE_DEPENDENCY_INFO,
            .bufferMemoryBarrierCount = 1, .pBufferMemoryBarriers = &b};
        d.barrier2(cb, &dep);
    } else {
        VkBufferMemoryBarrier b = {
            .sType = VK_STRUCTURE_TYPE_BUFFER_MEMORY_BARRIER,
            .srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT,
            .dstAccessMask = VK_ACCESS_MEMORY_READ_BIT | VK_ACCESS_MEMORY_WRITE_BIT,
            .srcQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED,
            .dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED,
            .buffer = dst, .offset = 0, .size = VK_WHOLE_SIZE
        };
        d.barrier(cb, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,
                  0, 0, NULL, 1, &b, 0, NULL);
    }
    uint64_t n = atomic_fetch_add_explicit(&copies, 1, memory_order_relaxed) + 1;
    bool bone = first_size == 9216 && !atomic_exchange_explicit(&logged_bones, true, memory_order_relaxed);
    if (n <= 8 || n == 1024 || n == 16384 || bone)
        __android_log_print(ANDROID_LOG_INFO, "GenshinCopySync",
            "POST_COPY #%" PRIu64 " %s -> %s cb=%p dst=%p regions=%u firstSize=%" PRIu64 " wholeBuffer transfer-write -> all-commands memory-read/write",
            n, entry, d.barrier_name, (void *)cb, (void *)dst, regions, first_size);
}
static VKAPI_ATTR void VKAPI_CALL copy_buffer(VkCommandBuffer cb, VkBuffer src, VkBuffer dst,
        uint32_t n, const VkBufferCopy *regions) {
    Device d = device_for(cb);
    d.copy(cb, src, dst, n, regions);
    post_copy(d, cb, dst, n, n ? regions[0].size : 0, "vkCmdCopyBuffer");
}
static VKAPI_ATTR void VKAPI_CALL copy_buffer2(VkCommandBuffer cb, const VkCopyBufferInfo2 *info) {
    Device d = device_for(cb);
    d.copy2(cb, info);
    post_copy(d, cb, info->dstBuffer, info->regionCount,
        info->regionCount ? info->pRegions[0].size : 0, "vkCmdCopyBuffer2");
}
static VKAPI_ATTR void VKAPI_CALL copy_buffer2khr(VkCommandBuffer cb, const VkCopyBufferInfo2 *info) {
    Device d = device_for(cb);
    d.copy2khr(cb, info);
    post_copy(d, cb, info->dstBuffer, info->regionCount,
        info->regionCount ? info->pRegions[0].size : 0, "vkCmdCopyBuffer2KHR");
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
    i->target = is_target();
    i->api_version = ci->pApplicationInfo ? ci->pApplicationInfo->apiVersion : VK_API_VERSION_1_0;
    pthread_mutex_lock(&mutex);
    i->next = instances; instances = i;
    pthread_mutex_unlock(&mutex);
    __android_log_print(ANDROID_LOG_INFO, "GenshinCopySync", "instance created, target=%d", i->target);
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
    d->copy = (PFN_vkCmdCopyBuffer)d->gdpa(*out, "vkCmdCopyBuffer");
    d->copy2 = (PFN_vkCmdCopyBuffer2)d->gdpa(*out, "vkCmdCopyBuffer2");
    d->copy2khr = (PFN_vkCmdCopyBuffer2KHR)d->gdpa(*out, "vkCmdCopyBuffer2KHR");
    d->barrier = (PFN_vkCmdPipelineBarrier)d->gdpa(*out, "vkCmdPipelineBarrier");
    bool sync2 = false;
    for (const VkBaseInStructure *p = ci->pNext; p; p = p->pNext) {
        if (p->sType == VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_SYNCHRONIZATION_2_FEATURES)
            sync2 = ((const VkPhysicalDeviceSynchronization2Features *)p)->synchronization2;
        else if (p->sType == VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES)
            sync2 = ((const VkPhysicalDeviceVulkan13Features *)p)->synchronization2;
    }
    d->barrier_name = "vkCmdPipelineBarrier";
    if (sync2) {
        const char *name = i.api_version >= VK_API_VERSION_1_3 ? "vkCmdPipelineBarrier2" : "vkCmdPipelineBarrier2KHR";
        d->barrier2 = (PFN_vkCmdPipelineBarrier2)d->gdpa(*out, name);
        if (d->barrier2) d->barrier_name = name;
    }
    char prop[PROP_VALUE_MAX] = {0};
    __system_property_get("debug.genshin.copy_sync", prop);
    d->enabled = i.target && strcmp(prop, "0");
    pthread_mutex_lock(&mutex);
    d->next = devices; devices = d;
    pthread_mutex_unlock(&mutex);
    __android_log_print(ANDROID_LOG_INFO, "GenshinCopySync", "device created, target=%d enabled=%d sync2_feature=%d barrier=%s", i.target, d->enabled, sync2, d->barrier_name);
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
    strcpy(p->description, "App-scoped post-copy dependency experiment");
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
    if (!strcmp(name, "vkCmdCopyBuffer")) return (PFN_vkVoidFunction)copy_buffer;
    if (!strcmp(name, "vkCmdCopyBuffer2") && d.copy2) return (PFN_vkVoidFunction)copy_buffer2;
    if (!strcmp(name, "vkCmdCopyBuffer2KHR") && d.copy2khr) return (PFN_vkVoidFunction)copy_buffer2khr;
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

    MATCH("vkEnumerateDeviceLayerProperties", vkEnumerateDeviceLayerProperties);
    MATCH("vkEnumerateDeviceExtensionProperties", vkEnumerateDeviceExtensionProperties);
    Instance i = instance_for(h);
    PFN_vkVoidFunction next = i.gipa ? i.gipa(h, name) : NULL;
    if (next) {
        MATCH("vkCmdCopyBuffer", copy_buffer);
        MATCH("vkCmdCopyBuffer2", copy_buffer2);
        MATCH("vkCmdCopyBuffer2KHR", copy_buffer2khr);
    }
    return i.gipa ? i.gipa(h, name) : NULL;
#undef MATCH
}
static VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL physical_proc(VkInstance h, const char *name) {
    Instance i = instance_for(h);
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
