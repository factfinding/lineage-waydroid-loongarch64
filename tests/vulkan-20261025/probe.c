#define VK_USE_PLATFORM_ANDROID_KHR
#include <vulkan/vulkan.h>
#include <android/native_window.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <dlfcn.h>
#include "shader.h"
#ifdef PROBE_JNI
#include <jni.h>
#include <android/native_window_jni.h>
#include <android/log.h>
#define PRINT(...) do { printf(__VA_ARGS__); __android_log_print(ANDROID_LOG_INFO,"VulkanProbe",__VA_ARGS__); } while(0)
#else
#define PRINT(...) printf(__VA_ARGS__)
#endif
#define CHECK(call) do { VkResult r=(call); if(r!=VK_SUCCESS){PRINT("FAIL %s: %d line %d\n",#call,r,__LINE__);return 1;} } while(0)
#define REQUIRE(c) do {if(!(c)){PRINT("FAIL %s line %d\n",#c,__LINE__);return 1;}}while(0)
static uint32_t memtype(VkPhysicalDevice p,uint32_t bits,VkMemoryPropertyFlags flags) {
 VkPhysicalDeviceMemoryProperties m; vkGetPhysicalDeviceMemoryProperties(p,&m);
 for(uint32_t i=0;i<m.memoryTypeCount;i++) if((bits&(1u<<i))&&(m.memoryTypes[i].propertyFlags&flags)==flags) return i;
 return UINT32_MAX;
}
static int probe(ANativeWindow *window) {
 setvbuf(stdout,NULL,_IONBF,0);
 const char *ext[]={"VK_KHR_surface","VK_KHR_android_surface"};
 VkApplicationInfo ai={.sType=VK_STRUCTURE_TYPE_APPLICATION_INFO,.pApplicationName="la64-vulkan-probe",.apiVersion=VK_API_VERSION_1_1};
 VkInstanceCreateInfo ici={.sType=VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,.pApplicationInfo=&ai,.enabledExtensionCount=window?2:0,.ppEnabledExtensionNames=ext};
 VkInstance instance;CHECK(vkCreateInstance(&ici,NULL,&instance));
 uint32_t count=0;CHECK(vkEnumeratePhysicalDevices(instance,&count,NULL));PRINT("device_count=%u\n",count);REQUIRE(count>0&&count<32);
 VkPhysicalDevice devices[32];CHECK(vkEnumeratePhysicalDevices(instance,&count,devices));VkPhysicalDevice p=devices[0];
 VkPhysicalDeviceDriverProperties driver={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DRIVER_PROPERTIES};
 VkPhysicalDeviceProperties2 prop={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2,.pNext=&driver};
 PFN_vkGetPhysicalDeviceProperties2 getprops=(PFN_vkGetPhysicalDeviceProperties2)vkGetInstanceProcAddr(instance,"vkGetPhysicalDeviceProperties2");REQUIRE(getprops);getprops(p,&prop);
 PRINT("gpu=%s vendor=%04x api=%u.%u.%u driver=%s info=%s\n",prop.properties.deviceName,prop.properties.vendorID,VK_VERSION_MAJOR(prop.properties.apiVersion),VK_VERSION_MINOR(prop.properties.apiVersion),VK_VERSION_PATCH(prop.properties.apiVersion),driver.driverName,driver.driverInfo);
 REQUIRE(prop.properties.vendorID==0x1002);REQUIRE(prop.properties.deviceType==VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU);
 VkSurfaceKHR surface=VK_NULL_HANDLE;
 if(window){VkAndroidSurfaceCreateInfoKHR sci={.sType=VK_STRUCTURE_TYPE_ANDROID_SURFACE_CREATE_INFO_KHR,.window=window};CHECK(vkCreateAndroidSurfaceKHR(instance,&sci,NULL,&surface));}
 uint32_t nq=0;vkGetPhysicalDeviceQueueFamilyProperties(p,&nq,NULL);REQUIRE(nq>0&&nq<=32);VkQueueFamilyProperties qp[32];vkGetPhysicalDeviceQueueFamilyProperties(p,&nq,qp);uint32_t q=UINT32_MAX;
 for(uint32_t i=0;i<nq;i++){VkBool32 present=1;if(window)CHECK(vkGetPhysicalDeviceSurfaceSupportKHR(p,i,surface,&present));if((qp[i].queueFlags&(VK_QUEUE_COMPUTE_BIT|VK_QUEUE_GRAPHICS_BIT))==(VK_QUEUE_COMPUTE_BIT|VK_QUEUE_GRAPHICS_BIT)&&present){q=i;break;}}REQUIRE(q!=UINT32_MAX);
 float priority=1;VkDeviceQueueCreateInfo qci={.sType=VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,.queueFamilyIndex=q,.queueCount=1,.pQueuePriorities=&priority};
 const char *deviceext="VK_KHR_swapchain";VkDeviceCreateInfo dci={.sType=VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,.queueCreateInfoCount=1,.pQueueCreateInfos=&qci,.enabledExtensionCount=window?1:0,.ppEnabledExtensionNames=&deviceext};
 VkDevice device;CHECK(vkCreateDevice(p,&dci,NULL,&device));VkQueue queue;vkGetDeviceQueue(device,q,0,&queue);
 enum{N=4096};VkBufferCreateInfo bci={.sType=VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO,.size=N*4,.usage=VK_BUFFER_USAGE_STORAGE_BUFFER_BIT|VK_BUFFER_USAGE_TRANSFER_DST_BIT,.sharingMode=VK_SHARING_MODE_EXCLUSIVE};VkBuffer buffer;CHECK(vkCreateBuffer(device,&bci,NULL,&buffer));
 VkMemoryRequirements req;vkGetBufferMemoryRequirements(device,buffer,&req);uint32_t mt=memtype(p,req.memoryTypeBits,VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);REQUIRE(mt!=UINT32_MAX);
 VkMemoryAllocateInfo mai={.sType=VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,.allocationSize=req.size,.memoryTypeIndex=mt};VkDeviceMemory memory;CHECK(vkAllocateMemory(device,&mai,NULL,&memory));CHECK(vkBindBufferMemory(device,buffer,memory,0));void *mapped;CHECK(vkMapMemory(device,memory,0,VK_WHOLE_SIZE,0,&mapped));memset(mapped,0,N*4);
 VkDescriptorSetLayoutBinding binding={.binding=0,.descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,.descriptorCount=1,.stageFlags=VK_SHADER_STAGE_COMPUTE_BIT};VkDescriptorSetLayoutCreateInfo slci={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO,.bindingCount=1,.pBindings=&binding};VkDescriptorSetLayout layout;CHECK(vkCreateDescriptorSetLayout(device,&slci,NULL,&layout));
 VkPipelineLayoutCreateInfo plci={.sType=VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO,.setLayoutCount=1,.pSetLayouts=&layout};VkPipelineLayout pl;CHECK(vkCreatePipelineLayout(device,&plci,NULL,&pl));
 VkShaderModuleCreateInfo smci={.sType=VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,.codeSize=sizeof(shader),.pCode=shader};VkShaderModule sm;CHECK(vkCreateShaderModule(device,&smci,NULL,&sm));
 VkComputePipelineCreateInfo cpci={.sType=VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO,.stage={.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,.stage=VK_SHADER_STAGE_COMPUTE_BIT,.module=sm,.pName="main"},.layout=pl};VkPipeline pipeline;CHECK(vkCreateComputePipelines(device,VK_NULL_HANDLE,1,&cpci,NULL,&pipeline));
 VkDescriptorPoolSize ps={VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1};VkDescriptorPoolCreateInfo dpci={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO,.maxSets=1,.poolSizeCount=1,.pPoolSizes=&ps};VkDescriptorPool pool;CHECK(vkCreateDescriptorPool(device,&dpci,NULL,&pool));VkDescriptorSetAllocateInfo dsai={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO,.descriptorPool=pool,.descriptorSetCount=1,.pSetLayouts=&layout};VkDescriptorSet ds;CHECK(vkAllocateDescriptorSets(device,&dsai,&ds));VkDescriptorBufferInfo dbi={buffer,0,N*4};VkWriteDescriptorSet w={.sType=VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET,.dstSet=ds,.descriptorCount=1,.descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,.pBufferInfo=&dbi};vkUpdateDescriptorSets(device,1,&w,0,NULL);
 VkCommandPoolCreateInfo pci={.sType=VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,.flags=VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT,.queueFamilyIndex=q};VkCommandPool cmdpool;CHECK(vkCreateCommandPool(device,&pci,NULL,&cmdpool));VkCommandBufferAllocateInfo cbai={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,.commandPool=cmdpool,.level=VK_COMMAND_BUFFER_LEVEL_PRIMARY,.commandBufferCount=1};VkCommandBuffer cb;CHECK(vkAllocateCommandBuffers(device,&cbai,&cb));
 VkFenceCreateInfo fci={.sType=VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};VkFence fence;CHECK(vkCreateFence(device,&fci,NULL,&fence));
 PFN_vkCmdDispatch dispatch=(PFN_vkCmdDispatch)vkGetDeviceProcAddr(device,"vkCmdDispatch");REQUIRE(dispatch);
 for(int round=0;round<8;round++){
  CHECK(vkResetCommandBuffer(cb,0));VkCommandBufferBeginInfo bi={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};CHECK(vkBeginCommandBuffer(cb,&bi));vkCmdBindPipeline(cb,VK_PIPELINE_BIND_POINT_COMPUTE,pipeline);vkCmdBindDescriptorSets(cb,VK_PIPELINE_BIND_POINT_COMPUTE,pl,0,1,&ds,0,NULL);dispatch(cb,N/64,1,1);
  VkMemoryBarrier mb={.sType=VK_STRUCTURE_TYPE_MEMORY_BARRIER,.srcAccessMask=VK_ACCESS_SHADER_WRITE_BIT,.dstAccessMask=VK_ACCESS_HOST_READ_BIT};vkCmdPipelineBarrier(cb,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&mb,0,NULL,0,NULL);CHECK(vkEndCommandBuffer(cb));VkSubmitInfo si={.sType=VK_STRUCTURE_TYPE_SUBMIT_INFO,.commandBufferCount=1,.pCommandBuffers=&cb};CHECK(vkQueueSubmit(queue,1,&si,fence));CHECK(vkWaitForFences(device,1,&fence,VK_TRUE,10000000000ull));
  for(uint32_t i=0;i<N;i++)REQUIRE(((uint32_t*)mapped)[i]==i*1664525u+1013904223u);
  memset(mapped,0,N*4);CHECK(vkResetFences(device,1,&fence));
 }
 PRINT("PASS compute: 8 rounds x 4096 exact uint32 results; pNext and proc-address calls\n");
 if(window){
  VkSurfaceCapabilitiesKHR caps;CHECK(vkGetPhysicalDeviceSurfaceCapabilitiesKHR(p,surface,&caps));uint32_t nf=0;CHECK(vkGetPhysicalDeviceSurfaceFormatsKHR(p,surface,&nf,NULL));REQUIRE(nf>0&&nf<64);VkSurfaceFormatKHR formats[64];CHECK(vkGetPhysicalDeviceSurfaceFormatsKHR(p,surface,&nf,formats));VkSurfaceFormatKHR fmt=formats[0];for(uint32_t i=0;i<nf;i++)if(formats[i].format==VK_FORMAT_R8G8B8A8_UNORM)fmt=formats[i];
  REQUIRE(caps.supportedUsageFlags&VK_IMAGE_USAGE_TRANSFER_DST_BIT);VkExtent2D size=caps.currentExtent;if(size.width==UINT32_MAX){size.width=ANativeWindow_getWidth(window);size.height=ANativeWindow_getHeight(window);}uint32_t ni=caps.minImageCount+1;if(caps.maxImageCount&&ni>caps.maxImageCount)ni=caps.maxImageCount;
  VkCompositeAlphaFlagBitsKHR alpha=VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR;if(!(caps.supportedCompositeAlpha&alpha))alpha=(VkCompositeAlphaFlagBitsKHR)(caps.supportedCompositeAlpha&(~caps.supportedCompositeAlpha+1));
  VkSwapchainCreateInfoKHR sci={.sType=VK_STRUCTURE_TYPE_SWAPCHAIN_CREATE_INFO_KHR,.surface=surface,.minImageCount=ni,.imageFormat=fmt.format,.imageColorSpace=fmt.colorSpace,.imageExtent=size,.imageArrayLayers=1,.imageUsage=VK_IMAGE_USAGE_TRANSFER_DST_BIT,.imageSharingMode=VK_SHARING_MODE_EXCLUSIVE,.preTransform=caps.currentTransform,.compositeAlpha=alpha,.presentMode=VK_PRESENT_MODE_FIFO_KHR,.clipped=VK_TRUE};VkSwapchainKHR sc;CHECK(vkCreateSwapchainKHR(device,&sci,NULL,&sc));CHECK(vkGetSwapchainImagesKHR(device,sc,&ni,NULL));REQUIRE(ni<16);VkImage imgs[16];CHECK(vkGetSwapchainImagesKHR(device,sc,&ni,imgs));VkSemaphoreCreateInfo semci={.sType=VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO};VkSemaphore acquire,done;CHECK(vkCreateSemaphore(device,&semci,NULL,&acquire));CHECK(vkCreateSemaphore(device,&semci,NULL,&done));
  for(int frame=0;frame<60;frame++){
   uint32_t index;CHECK(vkAcquireNextImageKHR(device,sc,10000000000ull,acquire,VK_NULL_HANDLE,&index));CHECK(vkResetCommandBuffer(cb,0));VkCommandBufferBeginInfo bi={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};CHECK(vkBeginCommandBuffer(cb,&bi));VkImageMemoryBarrier ib={.sType=VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER,.dstAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT,.oldLayout=VK_IMAGE_LAYOUT_UNDEFINED,.newLayout=VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,.srcQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED,.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED,.image=imgs[index],.subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1}};vkCmdPipelineBarrier(cb,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,VK_PIPELINE_STAGE_TRANSFER_BIT,0,0,NULL,0,NULL,1,&ib);VkClearColorValue color={{0.0f,0.5f,1.0f,1.0f}};vkCmdClearColorImage(cb,imgs[index],VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,&color,1,&ib.subresourceRange);ib.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;ib.dstAccessMask=0;ib.oldLayout=VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL;ib.newLayout=VK_IMAGE_LAYOUT_PRESENT_SRC_KHR;vkCmdPipelineBarrier(cb,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,0,0,NULL,0,NULL,1,&ib);CHECK(vkEndCommandBuffer(cb));VkPipelineStageFlags stage=VK_PIPELINE_STAGE_TRANSFER_BIT;VkSubmitInfo si={.sType=VK_STRUCTURE_TYPE_SUBMIT_INFO,.waitSemaphoreCount=1,.pWaitSemaphores=&acquire,.pWaitDstStageMask=&stage,.commandBufferCount=1,.pCommandBuffers=&cb,.signalSemaphoreCount=1,.pSignalSemaphores=&done};CHECK(vkQueueSubmit(queue,1,&si,fence));VkPresentInfoKHR present={.sType=VK_STRUCTURE_TYPE_PRESENT_INFO_KHR,.waitSemaphoreCount=1,.pWaitSemaphores=&done,.swapchainCount=1,.pSwapchains=&sc,.pImageIndices=&index};CHECK(vkQueuePresentKHR(queue,&present));CHECK(vkWaitForFences(device,1,&fence,VK_TRUE,10000000000ull));CHECK(vkQueueWaitIdle(queue));CHECK(vkResetFences(device,1,&fence));
  }
  PRINT("PASS Android surface/swapchain: 60 GPU clear/present frames %ux%u\n",size.width,size.height);vkDestroySemaphore(device,acquire,NULL);vkDestroySemaphore(device,done,NULL);vkDestroySwapchainKHR(device,sc,NULL);
 }
 CHECK(vkDeviceWaitIdle(device));vkDestroyFence(device,fence,NULL);vkDestroyCommandPool(device,cmdpool,NULL);vkDestroyDescriptorPool(device,pool,NULL);vkDestroyPipeline(device,pipeline,NULL);vkDestroyShaderModule(device,sm,NULL);vkDestroyPipelineLayout(device,pl,NULL);vkDestroyDescriptorSetLayout(device,layout,NULL);vkDestroyBuffer(device,buffer,NULL);vkUnmapMemory(device,memory);vkFreeMemory(device,memory,NULL);vkDestroyDevice(device,NULL);if(window)vkDestroySurfaceKHR(instance,surface,NULL);vkDestroyInstance(instance,NULL);PRINT("PASS clean teardown\n");return 0;
}
#ifdef PROBE_JNI
JNIEXPORT jint JNICALL Java_org_example_vulkanprobe_MainActivity_run(JNIEnv *env,jobject self,jobject surface){(void)self;ANativeWindow *window=ANativeWindow_fromSurface(env,surface);if(!window)return 2;int rc=probe(window);ANativeWindow_release(window);return rc;}
#else
int main(void){return probe(NULL);}
#endif
