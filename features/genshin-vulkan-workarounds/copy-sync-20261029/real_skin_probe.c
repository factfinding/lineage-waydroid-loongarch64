// Independent execution of captured Unity skinning SPIR-V; no game/system writes.
// API-visible difference between variants is the bone transfer->compute barrier.
#include <vulkan/vulkan.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <float.h>
#include <inttypes.h>
#define CHECK(x) do { VkResult r=(x); if(r!=VK_SUCCESS){fprintf(stderr,"VULKAN_FAIL line=%d result=%d call=%s\n",__LINE__,r,#x);exit(2);} }while(0)
#define REQUIRE(x) do {if(!(x)){fprintf(stderr,"REQUIRE_FAIL line=%d expr=%s\n",__LINE__,#x);exit(3);}}while(0)
typedef struct {VkBuffer b;VkDeviceMemory m;VkDeviceSize n;void *map;} Buffer;
typedef struct {unsigned char *p;size_t n;} Blob;
static VkInstance instance;static VkPhysicalDevice physical;static VkDevice device;static VkQueue queue;
static VkPhysicalDeviceMemoryProperties memory_props;static VkPhysicalDeviceProperties props;
static VkCommandPool pool;static VkCommandBuffer cmd;static VkFence fence;
static Blob read_blob(const char*root,int c,const char*name){
 char path[1024];if(c<0)snprintf(path,sizeof(path),"%s/%s",root,name);else snprintf(path,sizeof(path),"%s/case%d/%s",root,c,name);
 FILE*f=fopen(path,"rb");REQUIRE(f);REQUIRE(fseek(f,0,SEEK_END)==0);long n=ftell(f);REQUIRE(n>0&&n<100*1024*1024);rewind(f);
 Blob b={malloc((size_t)n),(size_t)n};REQUIRE(b.p);REQUIRE(fread(b.p,1,b.n,f)==b.n);REQUIRE(fclose(f)==0);return b;
}
static uint32_t mem_type(uint32_t bits,VkMemoryPropertyFlags flags){
 for(uint32_t i=0;i<memory_props.memoryTypeCount;i++)if((bits&(1u<<i))&&(memory_props.memoryTypes[i].propertyFlags&flags)==flags)return i;
 REQUIRE(0);return 0;
}
static Buffer buffer(VkDeviceSize n,VkBufferUsageFlags usage,int host){
 Buffer b={.n=n};VkBufferCreateInfo ci={.sType=VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO,.size=n,.usage=usage,.sharingMode=VK_SHARING_MODE_EXCLUSIVE};
 CHECK(vkCreateBuffer(device,&ci,NULL,&b.b));VkMemoryRequirements req;vkGetBufferMemoryRequirements(device,b.b,&req);
 VkMemoryPropertyFlags flags=host?(VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT):VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT;
 VkMemoryAllocateInfo ai={.sType=VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,.allocationSize=req.size,.memoryTypeIndex=mem_type(req.memoryTypeBits,flags)};
 CHECK(vkAllocateMemory(device,&ai,NULL,&b.m));CHECK(vkBindBufferMemory(device,b.b,b.m,0));
 if(host)CHECK(vkMapMemory(device,b.m,0,n,0,&b.map));return b;
}
static void drop(Buffer b){if(b.map)vkUnmapMemory(device,b.m);vkDestroyBuffer(device,b.b,NULL);vkFreeMemory(device,b.m,NULL);}
static void begin(void){CHECK(vkResetCommandBuffer(cmd,0));VkCommandBufferBeginInfo bi={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO,.flags=VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT};CHECK(vkBeginCommandBuffer(cmd,&bi));}
static void end_submit(void){CHECK(vkEndCommandBuffer(cmd));VkSubmitInfo si={.sType=VK_STRUCTURE_TYPE_SUBMIT_INFO,.commandBufferCount=1,.pCommandBuffers=&cmd};CHECK(vkQueueSubmit(queue,1,&si,fence));CHECK(vkWaitForFences(device,1,&fence,VK_TRUE,30000000000ull));CHECK(vkResetFences(device,1,&fence));}
static void copy(Buffer src,Buffer dst,VkDeviceSize so,VkDeviceSize dest,VkDeviceSize n){REQUIRE(so+n<=src.n&&dest+n<=dst.n);VkBufferCopy r={so,dest,n};const char *api=getenv("COPY_TEST_API");
 if(api) {
  VkBufferCopy2 region={.sType=VK_STRUCTURE_TYPE_BUFFER_COPY_2,.srcOffset=so,.dstOffset=dest,.size=n};
  VkCopyBufferInfo2 info={.sType=VK_STRUCTURE_TYPE_COPY_BUFFER_INFO_2,.srcBuffer=src.b,.dstBuffer=dst.b,.regionCount=1,.pRegions=&region};
  PFN_vkCmdCopyBuffer2 fn=(PFN_vkCmdCopyBuffer2)vkGetDeviceProcAddr(device,!strcmp(api,"khr") ? "vkCmdCopyBuffer2KHR" : "vkCmdCopyBuffer2");REQUIRE(fn);fn(cmd,&info);
 } else vkCmdCopyBuffer(cmd,src.b,dst.b,1,&r);}
static void barrier(Buffer b,VkPipelineStageFlags src,VkPipelineStageFlags dst,VkAccessFlags sa,VkAccessFlags da){
 VkBufferMemoryBarrier mb={.sType=VK_STRUCTURE_TYPE_BUFFER_MEMORY_BARRIER,.srcAccessMask=sa,.dstAccessMask=da,.srcQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED,.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED,.buffer=b.b,.offset=0,.size=VK_WHOLE_SIZE};
 vkCmdPipelineBarrier(cmd,src,dst,0,0,NULL,1,&mb,0,NULL);
}
static void initialize(void){
 VkApplicationInfo app={.sType=VK_STRUCTURE_TYPE_APPLICATION_INFO,.pApplicationName="CapturedUnitySkinOracle",.apiVersion=(getenv("COPY_TEST_SYNC2") || getenv("COPY_TEST_API")) ? VK_API_VERSION_1_3 : VK_API_VERSION_1_1};
 const char *layers[]={"VK_LAYER_LOCAL_genshin_copy_sync", "VK_LAYER_LOCAL_genshin_identity"};
 VkInstanceCreateInfo ici={.sType=VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,.pApplicationInfo=&app,.enabledLayerCount=getenv("COPY_TEST_IDENTITY") ? 2 : 1,.ppEnabledLayerNames=layers};CHECK(vkCreateInstance(&ici,NULL,&instance));
 uint32_t n=0;CHECK(vkEnumeratePhysicalDevices(instance,&n,NULL));REQUIRE(n>0&&n<16);VkPhysicalDevice ps[16];CHECK(vkEnumeratePhysicalDevices(instance,&n,ps));physical=ps[0];vkGetPhysicalDeviceProperties(physical,&props);vkGetPhysicalDeviceMemoryProperties(physical,&memory_props);REQUIRE(props.vendorID==0x1002 || (getenv("COPY_TEST_IDENTITY") && props.vendorID==0x13b5));
 uint32_t qn=0;vkGetPhysicalDeviceQueueFamilyProperties(physical,&qn,NULL);REQUIRE(qn<32);VkQueueFamilyProperties qp[32];vkGetPhysicalDeviceQueueFamilyProperties(physical,&qn,qp);uint32_t fam=UINT32_MAX;
 for(uint32_t i=0;i<qn;i++)if(qp[i].queueFlags&VK_QUEUE_COMPUTE_BIT){fam=i;break;}REQUIRE(fam!=UINT32_MAX);
 float priority=1;VkDeviceQueueCreateInfo qi={.sType=VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,.queueFamilyIndex=fam,.queueCount=1,.pQueuePriorities=&priority};
 VkPhysicalDeviceSynchronization2Features sf={.sType=VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_SYNCHRONIZATION_2_FEATURES,.synchronization2=VK_TRUE};
 const char *copy_ext="VK_KHR_copy_commands2";
 VkDeviceCreateInfo di={.sType=VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,.queueCreateInfoCount=1,.pQueueCreateInfos=&qi,.pNext=getenv("COPY_TEST_SYNC2") ? &sf : NULL,.enabledExtensionCount=getenv("COPY_TEST_API") ? 1 : 0,.ppEnabledExtensionNames=&copy_ext};CHECK(vkCreateDevice(physical,&di,NULL,&device));vkGetDeviceQueue(device,fam,0,&queue);
 VkCommandPoolCreateInfo pi={.sType=VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,.flags=VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT,.queueFamilyIndex=fam};CHECK(vkCreateCommandPool(device,&pi,NULL,&pool));
 VkCommandBufferAllocateInfo ca={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,.commandPool=pool,.level=VK_COMMAND_BUFFER_LEVEL_PRIMARY,.commandBufferCount=1};CHECK(vkAllocateCommandBuffers(device,&ca,&cmd));
 VkFenceCreateInfo fi={.sType=VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};CHECK(vkCreateFence(device,&fi,NULL,&fence));
 printf("DEVICE name=%s api=%u driver=%u queue=%u robustBufferAccess=disabled\n",props.deviceName,props.apiVersion,props.driverVersion,fam);
}
static float f32(const unsigned char*p){float f;memcpy(&f,p,4);return f;}
static int32_t i32(const unsigned char*p){int32_t x;memcpy(&x,p,4);return x;}
static double* oracle(Blob vb,Blob sk,Blob bones){
 size_t n=vb.n/40;REQUIRE(sk.n==n*32&&bones.n%64==0);double*out=malloc(n*3*sizeof(double));REQUIRE(out);
 for(size_t v=0;v<n;v++) { for(int r=0;r<3;r++){
  double val=0;
  for(int k=0;k<4;k++){int32_t ix=i32(sk.p+v*32+16+k*4);REQUIRE(ix>=0&&(size_t)ix<bones.n/64);const unsigned char*m=bones.p+(size_t)ix*64;
   double t=f32(m+(12+r)*4);for(int j=0;j<3;j++)t+=(double)f32(m+(j*4+r)*4)*f32(vb.p+v*40+j*4);val+=(double)f32(sk.p+v*32+k*4)*t;}
  out[v*3+r]=val;REQUIRE(isfinite(val));
 }}
 return out;
}
static uint64_t hash64(const unsigned char*p,size_t n){uint64_t h=1469598103934665603ull;for(size_t i=0;i<n;i++){h^=p[i];h*=1099511628211ull;}return h;}
int main(int argc,char**argv){
 setvbuf(stdout,NULL,_IONBF,0);REQUIRE(argc==8);const char*root=argv[1];int ci=atoi(argv[2]),sync=atoi(argv[3]),alternate=atoi(argv[4]),rounds=atoi(argv[5]);const char*outname=argv[6];int dump=atoi(argv[7]);
 REQUIRE(ci>=0&&ci<6&&(sync==0||sync==1)&&(alternate==0||alternate==1)&&rounds>0&&rounds<=1024);
 Blob shader=read_blob(root,-1,"shader.spv"),vb=read_blob(root,ci,"source.bin"),sk=read_blob(root,ci,"skin.bin"),ba=read_blob(root,ci,"bones-a.bin"),bb=read_blob(root,ci,"bones-b.bin");
 REQUIRE(vb.n%40==0&&ba.n==bb.n);uint32_t vertices=(uint32_t)(vb.n/40);double*expect[2]={oracle(vb,sk,ba),oracle(vb,sk,bb)};
 double pose_delta=0;for(size_t i=0;i<(size_t)vertices*3;i++){double d=fabs(expect[0][i]-expect[1][i]);if(d>pose_delta)pose_delta=d;}
 printf("CASE case=%d barrier=%d alternating=%d rounds=%d vertices=%u bones=%zu pose_delta=%.9g\n",ci,sync,alternate,rounds,vertices,ba.n/64,pose_delta);
 initialize();VkDeviceSize guard=256;while(guard<props.limits.minStorageBufferOffsetAlignment)guard*=2;REQUIRE(guard%props.limits.minStorageBufferOffsetAlignment==0);
 VkDeviceSize output_size=vb.n+guard*2;
 Buffer source=buffer(vb.n,VK_BUFFER_USAGE_STORAGE_BUFFER_BIT|VK_BUFFER_USAGE_TRANSFER_DST_BIT,0),skin=buffer(sk.n,VK_BUFFER_USAGE_STORAGE_BUFFER_BIT|VK_BUFFER_USAGE_TRANSFER_DST_BIT,0),bones=buffer(ba.n,VK_BUFFER_USAGE_STORAGE_BUFFER_BIT|VK_BUFFER_USAGE_TRANSFER_DST_BIT,0);
 Buffer output=buffer(output_size,VK_BUFFER_USAGE_STORAGE_BUFFER_BIT|VK_BUFFER_USAGE_TRANSFER_SRC_BIT|VK_BUFFER_USAGE_TRANSFER_DST_BIT,0),readback=buffer(output_size,VK_BUFFER_USAGE_TRANSFER_DST_BIT,1),bone_upload=buffer(ba.n,VK_BUFFER_USAGE_TRANSFER_SRC_BIT,1),ubo=buffer(4,VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT,1);
 memcpy(ubo.map,&vertices,4);
 VkDeviceSize initial_size=vb.n+sk.n+output_size+ba.n;Buffer upload=buffer(initial_size,VK_BUFFER_USAGE_TRANSFER_SRC_BIT,1);unsigned char*up=upload.map;
 memcpy(up,vb.p,vb.n);memcpy(up+vb.n,sk.p,sk.n);memset(up+vb.n+sk.n,0xA5,(size_t)output_size);memcpy(up+vb.n+sk.n+output_size,ba.p,ba.n);
 begin();copy(upload,source,0,0,vb.n);copy(upload,skin,vb.n,0,sk.n);copy(upload,output,vb.n+sk.n,0,output_size);copy(upload,bones,vb.n+sk.n+output_size,0,ba.n);
 VkMemoryBarrier all={.sType=VK_STRUCTURE_TYPE_MEMORY_BARRIER,.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT,.dstAccessMask=VK_ACCESS_SHADER_READ_BIT|VK_ACCESS_SHADER_WRITE_BIT};vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,0,1,&all,0,NULL,0,NULL);end_submit();
 VkDescriptorSetLayoutBinding sb[4];memset(sb,0,sizeof(sb));for(uint32_t i=0;i<4;i++){sb[i].binding=i;sb[i].descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;sb[i].descriptorCount=1;sb[i].stageFlags=VK_SHADER_STAGE_COMPUTE_BIT;}
 VkDescriptorSetLayoutBinding ub={.binding=0,.descriptorType=VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER,.descriptorCount=1,.stageFlags=VK_SHADER_STAGE_COMPUTE_BIT};
 VkDescriptorSetLayout layouts[2];VkDescriptorSetLayoutCreateInfo li={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO,.bindingCount=4,.pBindings=sb};CHECK(vkCreateDescriptorSetLayout(device,&li,NULL,&layouts[0]));li.bindingCount=1;li.pBindings=&ub;CHECK(vkCreateDescriptorSetLayout(device,&li,NULL,&layouts[1]));
 VkPipelineLayout layout;VkPipelineLayoutCreateInfo pl={.sType=VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO,.setLayoutCount=2,.pSetLayouts=layouts};CHECK(vkCreatePipelineLayout(device,&pl,NULL,&layout));
 VkShaderModule sm;VkShaderModuleCreateInfo si={.sType=VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,.codeSize=shader.n,.pCode=(uint32_t*)shader.p};CHECK(vkCreateShaderModule(device,&si,NULL,&sm));
 VkComputePipelineCreateInfo pc={.sType=VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO,.stage={.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,.stage=VK_SHADER_STAGE_COMPUTE_BIT,.module=sm,.pName="main"},.layout=layout};VkPipeline pipeline;CHECK(vkCreateComputePipelines(device,VK_NULL_HANDLE,1,&pc,NULL,&pipeline));
 VkDescriptorPoolSize ps[2]={{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,4},{VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER,1}};VkDescriptorPool dp;VkDescriptorPoolCreateInfo dpi={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO,.maxSets=2,.poolSizeCount=2,.pPoolSizes=ps};CHECK(vkCreateDescriptorPool(device,&dpi,NULL,&dp));VkDescriptorSet sets[2];VkDescriptorSetAllocateInfo da={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO,.descriptorPool=dp,.descriptorSetCount=2,.pSetLayouts=layouts};CHECK(vkAllocateDescriptorSets(device,&da,sets));
 VkDescriptorBufferInfo infos[5]={{source.b,0,source.n},{skin.b,0,skin.n},{bones.b,0,bones.n},{output.b,guard,vb.n},{ubo.b,0,4}};
 VkWriteDescriptorSet writes[5];memset(writes,0,sizeof(writes));for(uint32_t i=0;i<5;i++){writes[i].sType=VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET;writes[i].dstSet=sets[i==4?1:0];writes[i].dstBinding=i==4?0:i;writes[i].descriptorCount=1;writes[i].descriptorType=i==4?VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER:VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;writes[i].pBufferInfo=&infos[i];}vkUpdateDescriptorSets(device,5,writes,0,NULL);
 uint64_t total_bad=0,total_guard=0,total_nonfinite=0,total_stale=0;double maxerr=0;uint64_t last_hash=0;int failed_rounds=0;int lastpose=0;
 for(int round=0;round<rounds;round++){
  int pose=alternate?(round&1):0;memcpy(bone_upload.map,pose?bb.p:ba.p,ba.n);
  begin();copy(bone_upload,bones,0,0,ba.n);
  if(sync)barrier(bones,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,VK_ACCESS_TRANSFER_WRITE_BIT,VK_ACCESS_SHADER_READ_BIT);
  vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pipeline);vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,layout,0,2,sets,0,NULL);vkCmdDispatch(cmd,(vertices+63)/64,1,1);
  barrier(output,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_ACCESS_SHADER_WRITE_BIT,VK_ACCESS_TRANSFER_READ_BIT);copy(output,readback,0,0,output_size);barrier(readback,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_HOST_BIT,VK_ACCESS_TRANSFER_WRITE_BIT,VK_ACCESS_HOST_READ_BIT);end_submit();
  const unsigned char*p=(const unsigned char*)readback.map;uint64_t bad=0,guard_bad=0,nonfinite=0,stale=0;double roundmax=0;
  for(VkDeviceSize i=0;i<guard;i++){if(p[i]!=0xA5)guard_bad++;if(p[guard+vb.n+i]!=0xA5)guard_bad++;}
  for(uint32_t v=0;v<vertices;v++){int mismatch=0,prev_match=1;for(int r=0;r<3;r++){double got=f32(p+guard+(size_t)v*40+r*4);double ex=expect[pose][(size_t)v*3+r],prev=expect[lastpose][(size_t)v*3+r];double tol=2e-5+fabs(ex)*2e-5;double e=fabs(got-ex);if(!isfinite(got)){nonfinite++;e=DBL_MAX;}if(e>roundmax)roundmax=e;if(e>tol)mismatch=1;if(!isfinite(got)||fabs(got-prev)>2e-5+fabs(prev)*2e-5)prev_match=0;}if(mismatch){bad++;if(prev_match)stale++;}}
  last_hash=hash64(p+guard,vb.n);if(roundmax>maxerr)maxerr=roundmax;total_bad+=bad;total_guard+=guard_bad;total_nonfinite+=nonfinite;total_stale+=stale;
  if(bad||guard_bad||nonfinite){failed_rounds++;printf("MISMATCH round=%d pose=%d bad_vertices=%"PRIu64" prev_pose_matches=%"PRIu64" nonfinite=%"PRIu64" guard=%"PRIu64" max_error=%.9g\n",round,pose,bad,stale,nonfinite,guard_bad,roundmax);}
  lastpose=pose;
 }
 if(dump){FILE*f=fopen(outname,"wb");REQUIRE(f);REQUIRE(fwrite((unsigned char*)readback.map+guard,1,vb.n,f)==vb.n);REQUIRE(fclose(f)==0);}
 printf("RESULT case=%d barrier=%d alternating=%d rounds=%d failed_rounds=%d bad_vertices=%"PRIu64" prev_pose_matches=%"PRIu64" nonfinite=%"PRIu64" guard_errors=%"PRIu64" max_error=%.9g hash=%016"PRIx64"\n",ci,sync,alternate,rounds,failed_rounds,total_bad,total_stale,total_nonfinite,total_guard,maxerr,last_hash);
 CHECK(vkDeviceWaitIdle(device));vkDestroyDescriptorPool(device,dp,NULL);vkDestroyPipeline(device,pipeline,NULL);vkDestroyShaderModule(device,sm,NULL);vkDestroyPipelineLayout(device,layout,NULL);vkDestroyDescriptorSetLayout(device,layouts[0],NULL);vkDestroyDescriptorSetLayout(device,layouts[1],NULL);
 drop(source);drop(skin);drop(bones);drop(output);drop(readback);drop(bone_upload);drop(ubo);drop(upload);vkDestroyFence(device,fence,NULL);vkDestroyCommandPool(device,pool,NULL);vkDestroyDevice(device,NULL);vkDestroyInstance(instance,NULL);
 free(shader.p);free(vb.p);free(sk.p);free(ba.p);free(bb.p);free(expect[0]);free(expect[1]);return failed_rounds?1:0;
}
