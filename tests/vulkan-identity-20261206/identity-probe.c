// Vulkan identity and buffer-copy probe for the Waydroid RADV per-app GPU
// identity and the drirc copy barrier. Mesa names the process by the basename
// of argv[0], so run copies of this binary named like packages. Prints one
// JSON line: the identity fields, hashes of the capability fields (which the
// identity must not change), the query-path consistency checks and the result
// of a vkCmdCopyBuffer that is checked on the host.
#include <vulkan/vulkan.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(x) do { VkResult r = (x); if (r != VK_SUCCESS) { fprintf(stderr, "%s = %d\n", #x, r); exit(1); } } while (0)
static uint64_t hash(const void *p, size_t n) {
    const unsigned char *b = p; uint64_t h = 1469598103934665603ULL;
    while (n--) { h ^= *b++; h *= 1099511628211ULL; }
    return h;
}
#include "field_hashes.h"
static int properties_equal(const VkPhysicalDeviceProperties *a, const VkPhysicalDeviceProperties *b) {
    return a->apiVersion == b->apiVersion && a->driverVersion == b->driverVersion && a->vendorID == b->vendorID &&
        a->deviceID == b->deviceID && a->deviceType == b->deviceType && !strcmp(a->deviceName, b->deviceName) &&
        !memcmp(a->pipelineCacheUUID, b->pipelineCacheUUID, 16) &&
        hash_VkPhysicalDeviceLimits(&a->limits) == hash_VkPhysicalDeviceLimits(&b->limits) &&
        hash_VkPhysicalDeviceSparseProperties(&a->sparseProperties) == hash_VkPhysicalDeviceSparseProperties(&b->sparseProperties);
}
static uint64_t memory_hash(const VkPhysicalDeviceMemoryProperties *m) {
    uint64_t h = m->memoryTypeCount;
    for (uint32_t j = 0; j < m->memoryTypeCount; ++j) h = h * 1099511628211ULL ^ hash(&m->memoryTypes[j], sizeof(m->memoryTypes[j]));
    h = h * 1099511628211ULL ^ m->memoryHeapCount;
    for (uint32_t j = 0; j < m->memoryHeapCount; ++j) {
        h = h * 1099511628211ULL ^ m->memoryHeaps[j].size;
        h = h * 1099511628211ULL ^ m->memoryHeaps[j].flags;
    }
    return h;
}
static VkBuffer buffer(VkDevice dev, const VkPhysicalDeviceMemoryProperties *m, VkDeviceSize size, VkBufferUsageFlags usage,
                       VkDeviceMemory *memory, void **map) {
    VkBufferCreateInfo bi = {.sType = VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, .size = size, .usage = usage};
    VkBuffer b; CHECK(vkCreateBuffer(dev, &bi, NULL, &b));
    VkMemoryRequirements r; vkGetBufferMemoryRequirements(dev, b, &r);
    const VkMemoryPropertyFlags want = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
    uint32_t t = 0;
    while (t < m->memoryTypeCount && (!(r.memoryTypeBits & (1u << t)) || (m->memoryTypes[t].propertyFlags & want) != want)) ++t;
    if (t == m->memoryTypeCount) exit(10);
    VkMemoryAllocateInfo ai = {.sType = VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .allocationSize = r.size, .memoryTypeIndex = t};
    CHECK(vkAllocateMemory(dev, &ai, NULL, memory));
    CHECK(vkBindBufferMemory(dev, b, *memory, 0));
    CHECK(vkMapMemory(dev, *memory, 0, VK_WHOLE_SIZE, 0, map));
    return b;
}
// 64 rounds: fill the source, copy 9216 bytes (Genshin's bone block size) at
// an offset with vkCmdCopyBuffer, and compare the destination on the host.
static const char *copy_test(VkDevice dev, VkQueue queue, uint32_t qi, const VkPhysicalDeviceMemoryProperties *m) {
    const VkDeviceSize size = 9216, offset = 256;
    VkDeviceMemory sm, dm; void *sp, *dp;
    VkBuffer src = buffer(dev, m, size, VK_BUFFER_USAGE_TRANSFER_SRC_BIT, &sm, &sp);
    VkBuffer dst = buffer(dev, m, size + offset, VK_BUFFER_USAGE_TRANSFER_DST_BIT, &dm, &dp);
    VkCommandPoolCreateInfo pi = {.sType = VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,
                                  .flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT, .queueFamilyIndex = qi};
    VkCommandPool pool; CHECK(vkCreateCommandPool(dev, &pi, NULL, &pool));
    VkCommandBufferAllocateInfo ci = {.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO, .commandPool = pool,
                                      .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY, .commandBufferCount = 1};
    VkCommandBuffer cb; CHECK(vkAllocateCommandBuffers(dev, &ci, &cb));
    const char *result = "PASS";
    for (uint32_t round = 0; round < 64 && !strcmp(result, "PASS"); ++round) {
        for (VkDeviceSize i = 0; i < size / 4; ++i) ((uint32_t *)sp)[i] = (uint32_t)(i * 2654435761u) ^ round;
        memset(dp, 0, size + offset);
        VkCommandBufferBeginInfo bi = {.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO,
                                       .flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT};
        CHECK(vkBeginCommandBuffer(cb, &bi));
        VkBufferCopy region = {.srcOffset = 0, .dstOffset = offset, .size = size};
        vkCmdCopyBuffer(cb, src, dst, 1, &region);
        CHECK(vkEndCommandBuffer(cb));
        VkSubmitInfo si = {.sType = VK_STRUCTURE_TYPE_SUBMIT_INFO, .commandBufferCount = 1, .pCommandBuffers = &cb};
        CHECK(vkQueueSubmit(queue, 1, &si, VK_NULL_HANDLE));
        CHECK(vkQueueWaitIdle(queue));
        if (memcmp((char *)dp + offset, sp, size)) result = "MISMATCH";
        for (VkDeviceSize i = 0; i < offset; ++i) if (((char *)dp)[i]) result = "OVERWRITE";
        CHECK(vkResetCommandBuffer(cb, 0));
    }
    vkDestroyCommandPool(dev, pool, NULL);
    vkDestroyBuffer(dev, src, NULL); vkDestroyBuffer(dev, dst, NULL);
    vkFreeMemory(dev, sm, NULL); vkFreeMemory(dev, dm, NULL);
    return result;
}
int main(void) {
    const char *ext = "VK_KHR_get_physical_device_properties2";
    VkApplicationInfo ai = {.sType = VK_STRUCTURE_TYPE_APPLICATION_INFO, .apiVersion = VK_API_VERSION_1_2};
    VkInstanceCreateInfo ci = {.sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO, .pApplicationInfo = &ai,
                               .enabledExtensionCount = 1, .ppEnabledExtensionNames = &ext};
    VkInstance in; CHECK(vkCreateInstance(&ci, NULL, &in));
    uint32_t n = 0; CHECK(vkEnumeratePhysicalDevices(in, &n, NULL)); if (!n) return 2;
    VkPhysicalDevice *pd = calloc(n, sizeof(*pd)); CHECK(vkEnumeratePhysicalDevices(in, &n, pd));
    VkPhysicalDeviceProperties p = {0}; vkGetPhysicalDeviceProperties(pd[0], &p);
    VkPhysicalDeviceDriverProperties dr = {.sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DRIVER_PROPERTIES};
    VkPhysicalDeviceIDProperties ids = {.sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ID_PROPERTIES, .pNext = &dr};
    VkPhysicalDeviceProperties2 p2 = {.sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2, .pNext = &ids};
    PFN_vkGetPhysicalDeviceProperties2 core = (PFN_vkGetPhysicalDeviceProperties2)vkGetInstanceProcAddr(in, "vkGetPhysicalDeviceProperties2");
    PFN_vkGetPhysicalDeviceProperties2KHR khr = (PFN_vkGetPhysicalDeviceProperties2KHR)vkGetInstanceProcAddr(in, "vkGetPhysicalDeviceProperties2KHR");
    if (!core || !khr) return 3;
    core(pd[0], &p2); if (!properties_equal(&p, &p2.properties)) return 4;
    VkPhysicalDeviceDriverProperties saved = dr;
    khr(pd[0], &p2); if (!properties_equal(&p, &p2.properties) || memcmp(&dr, &saved, sizeof(dr))) return 5;
    VkPhysicalDeviceVulkan12Properties v12 = {.sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_PROPERTIES};
    p2.pNext = &v12; core(pd[0], &p2);
    if (v12.driverID != dr.driverID || strcmp(v12.driverName, dr.driverName) || strcmp(v12.driverInfo, dr.driverInfo)) return 6;
    VkPhysicalDeviceFeatures f = {0}; vkGetPhysicalDeviceFeatures(pd[0], &f);
    VkPhysicalDeviceMemoryProperties m = {0}; vkGetPhysicalDeviceMemoryProperties(pd[0], &m);
    uint32_t qn = 0; vkGetPhysicalDeviceQueueFamilyProperties(pd[0], &qn, NULL);
    VkQueueFamilyProperties *q = calloc(qn, sizeof(*q)); vkGetPhysicalDeviceQueueFamilyProperties(pd[0], &qn, q);
    uint32_t qi = 0; while (qi < qn && !(q[qi].queueFlags & VK_QUEUE_COMPUTE_BIT)) ++qi; if (qi == qn) return 7;
    float priority = 1;
    VkDeviceQueueCreateInfo qc = {.sType = VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO, .queueFamilyIndex = qi, .queueCount = 1,
                                  .pQueuePriorities = &priority};
    VkDeviceCreateInfo dc = {.sType = VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, .queueCreateInfoCount = 1, .pQueueCreateInfos = &qc};
    VkDevice dev; CHECK(vkCreateDevice(pd[0], &dc, NULL, &dev));
    VkQueue queue; vkGetDeviceQueue(dev, qi, 0, &queue);
    const char *copy = copy_test(dev, queue, qi, &m);
    CHECK(vkDeviceWaitIdle(dev));
    printf("{\"name\":\"%s\",\"vendor\":\"0x%04x\",\"device\":\"0x%08x\",\"type\":%d,\"driverVersion\":\"%u.%u.%u\",\"driverID\":%d,"
           "\"driverName\":\"%s\",\"driverInfo\":\"%s\",\"apiVersion\":%u,\"conformance\":\"%u.%u.%u.%u\",\"limitsHash\":\"%llx\","
           "\"featuresHash\":\"%llx\",\"memoryHash\":\"%llx\",\"queuesHash\":\"%llx\",\"cacheUUIDHash\":\"%llx\","
           "\"deviceUUIDHash\":\"%llx\",\"driverUUIDHash\":\"%llx\",\"queries\":\"PASS\",\"copy\":\"%s\"}\n",
           p.deviceName, p.vendorID, p.deviceID, p.deviceType, VK_API_VERSION_MAJOR(p.driverVersion),
           VK_API_VERSION_MINOR(p.driverVersion), VK_API_VERSION_PATCH(p.driverVersion), dr.driverID, dr.driverName, dr.driverInfo,
           p.apiVersion, dr.conformanceVersion.major, dr.conformanceVersion.minor, dr.conformanceVersion.subminor,
           dr.conformanceVersion.patch, (unsigned long long)hash_VkPhysicalDeviceLimits(&p.limits),
           (unsigned long long)hash(&f, sizeof(f)), (unsigned long long)memory_hash(&m), (unsigned long long)hash(q, qn * sizeof(*q)),
           (unsigned long long)hash(p.pipelineCacheUUID, 16), (unsigned long long)hash(ids.deviceUUID, 16),
           (unsigned long long)hash(ids.driverUUID, 16), copy);
    vkDestroyDevice(dev, NULL); vkDestroyInstance(in, NULL); free(q); free(pd);
    return strcmp(copy, "PASS") ? 11 : 0;
}
