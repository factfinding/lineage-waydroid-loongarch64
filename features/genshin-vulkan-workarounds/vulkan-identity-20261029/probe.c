#include <vulkan/vulkan.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <stddef.h>
#define PROP_BYTES (offsetof(VkPhysicalDeviceProperties,sparseProperties)+sizeof(VkPhysicalDeviceSparseProperties))
#define CHECK(x) do { VkResult r=(x); if(r != VK_SUCCESS) {fprintf(stderr,"%s = %d\n",#x,r);exit(1);} } while(0)
static uint64_t hash(const void *p,size_t n) { const unsigned char *b=p; uint64_t h=1469598103934665603ULL; while(n--) {h^=*b++;h*=1099511628211ULL;} return h; }
#include "field_hashes.h"
static int properties_equal(const VkPhysicalDeviceProperties *a,const VkPhysicalDeviceProperties *b) {
 return a->apiVersion==b->apiVersion && a->driverVersion==b->driverVersion && a->vendorID==b->vendorID && a->deviceID==b->deviceID && a->deviceType==b->deviceType && !strcmp(a->deviceName,b->deviceName) && !memcmp(a->pipelineCacheUUID,b->pipelineCacheUUID,16) && hash_VkPhysicalDeviceLimits(&a->limits)==hash_VkPhysicalDeviceLimits(&b->limits) && hash_VkPhysicalDeviceSparseProperties(&a->sparseProperties)==hash_VkPhysicalDeviceSparseProperties(&b->sparseProperties);
}
static uint64_t memory_hash(const VkPhysicalDeviceMemoryProperties *m) {
 uint64_t h=m->memoryTypeCount;
 for(uint32_t j=0;j<m->memoryTypeCount;++j)h=h*1099511628211ULL^hash(&m->memoryTypes[j],sizeof(m->memoryTypes[j]));
 h=h*1099511628211ULL^m->memoryHeapCount;
 for(uint32_t j=0;j<m->memoryHeapCount;++j) { h=h*1099511628211ULL^m->memoryHeaps[j].size;h=h*1099511628211ULL^m->memoryHeaps[j].flags; }
 return h;
}
int main(int argc,char **argv) {
    const int layered=argc>1 && !strcmp(argv[1],"--layer");
    const int target=!strcmp(argv[0],"com.miHoYo.ys.bilibili") || (argc>2 && !strcmp(argv[2],"--expect-target"));
    const char *layer="VK_LAYER_LOCAL_genshin_identity";
    const char *ext="VK_KHR_get_physical_device_properties2";
    VkApplicationInfo ai={.sType=VK_STRUCTURE_TYPE_APPLICATION_INFO,.apiVersion=VK_API_VERSION_1_2};
    VkInstanceCreateInfo ci={.sType=VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,.pApplicationInfo=&ai,
        .enabledLayerCount=layered,.ppEnabledLayerNames=&layer,.enabledExtensionCount=1,.ppEnabledExtensionNames=&ext};
    VkInstance in; CHECK(vkCreateInstance(&ci,NULL,&in));
    uint32_t n=0;CHECK(vkEnumeratePhysicalDevices(in,&n,NULL)); if(!n)return 2;
    VkPhysicalDevice *pd=calloc(n,sizeof(*pd));CHECK(vkEnumeratePhysicalDevices(in,&n,pd));
    VkPhysicalDeviceProperties p={0};vkGetPhysicalDeviceProperties(pd[0],&p);
    VkPhysicalDeviceDriverProperties dr={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DRIVER_PROPERTIES};
    VkPhysicalDeviceIDProperties ids={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ID_PROPERTIES,.pNext=&dr};
    VkPhysicalDeviceProperties2 p2={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2,.pNext=&ids};
    PFN_vkGetPhysicalDeviceProperties2 core=(PFN_vkGetPhysicalDeviceProperties2)vkGetInstanceProcAddr(in,"vkGetPhysicalDeviceProperties2");
    PFN_vkGetPhysicalDeviceProperties2KHR khr=(PFN_vkGetPhysicalDeviceProperties2KHR)vkGetInstanceProcAddr(in,"vkGetPhysicalDeviceProperties2KHR");
    if(!core||!khr)return 3;
    core(pd[0],&p2); if(!properties_equal(&p,&p2.properties))return 4;
    VkPhysicalDeviceDriverProperties saved=dr;
    khr(pd[0],&p2);if(!properties_equal(&p,&p2.properties)||memcmp(&dr,&saved,sizeof(dr)))return 5;
    VkPhysicalDeviceVulkan12Properties v12={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_PROPERTIES};
    p2.pNext=&v12;core(pd[0],&p2);
    if(v12.driverID!=dr.driverID||strcmp(v12.driverName,dr.driverName)||strcmp(v12.driverInfo,dr.driverInfo))return 6;
    VkPhysicalDeviceFeatures f={0};vkGetPhysicalDeviceFeatures(pd[0],&f);
    VkPhysicalDeviceMemoryProperties m={0};vkGetPhysicalDeviceMemoryProperties(pd[0],&m);
    uint32_t qn=0;vkGetPhysicalDeviceQueueFamilyProperties(pd[0],&qn,NULL);
    VkQueueFamilyProperties *q=calloc(qn,sizeof(*q));vkGetPhysicalDeviceQueueFamilyProperties(pd[0],&qn,q);
    uint32_t qi=0;while(qi<qn&&!(q[qi].queueFlags&VK_QUEUE_COMPUTE_BIT))++qi;if(qi==qn)return 7;
    float priority=1;
    VkDeviceQueueCreateInfo qc={.sType=VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,.queueFamilyIndex=qi,.queueCount=1,.pQueuePriorities=&priority};
    VkDeviceCreateInfo dc={.sType=VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,.queueCreateInfoCount=1,.pQueueCreateInfos=&qc};
    VkDevice dev;CHECK(vkCreateDevice(pd[0],&dc,NULL,&dev));
    VkQueue queue;vkGetDeviceQueue(dev,qi,0,&queue);CHECK(vkQueueWaitIdle(queue));CHECK(vkDeviceWaitIdle(dev));
    if(layered&&target&&(p.vendorID!=0x13b5||p.deviceID!=0xa8620004||strcmp(p.deviceName,"Mali-G710")||dr.driverID!=VK_DRIVER_ID_ARM_PROPRIETARY))return 8;
    if((!layered||!target)&&p.vendorID!=0x1002)return 9;
    printf("{\"layer\":%d,\"target\":%d,\"name\":\"%s\",\"vendor\":%u,\"device\":%u,\"driverVersion\":%u,\"driverID\":%d,\"driverName\":\"%s\",\"driverInfo\":\"%s\",\"apiVersion\":%u,\"limitsHash\":\"%llx\",\"featuresHash\":\"%llx\",\"memoryHash\":\"%llx\",\"queuesHash\":\"%llx\",\"cacheUUIDHash\":\"%llx\",\"deviceUUIDHash\":\"%llx\",\"driverUUIDHash\":\"%llx\",\"queries\":\"old/core/KHR/vulkan12 PASS\",\"deviceCreation\":\"PASS\"}\n",
        layered,target,p.deviceName,p.vendorID,p.deviceID,p.driverVersion,dr.driverID,dr.driverName,dr.driverInfo,p.apiVersion,
        (unsigned long long)hash_VkPhysicalDeviceLimits(&p.limits),(unsigned long long)hash(&f,sizeof(f)),
        (unsigned long long)memory_hash(&m),(unsigned long long)hash(q,qn*sizeof(*q)),
        (unsigned long long)hash(p.pipelineCacheUUID,16),(unsigned long long)hash(ids.deviceUUID,16),(unsigned long long)hash(ids.driverUUID,16));
    vkDestroyDevice(dev,NULL);vkDestroyInstance(in,NULL);free(q);free(pd);return 0;
}
