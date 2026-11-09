// Independent Vulkan render/readback oracle. No game or system configuration writes.
#include <vulkan/vulkan.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <unistd.h>
#include "shaders.h"
#include "fixtures.h"
#define W 128
#define H 128
#define CHECK(x) do { VkResult r_=(x); if(r_!=VK_SUCCESS){fprintf(stderr,"FAIL line=%d call=%s result=%d\n",__LINE__,#x,r_);exit(2);} }while(0)
#define REQUIRE(x) do {if(!(x)){fprintf(stderr,"FAIL line=%d check=%s\n",__LINE__,#x);exit(3);}}while(0)
typedef struct {VkBuffer b;VkDeviceMemory m;void *ptr;VkDeviceSize size;} Buffer;
typedef struct {VkImage im;VkDeviceMemory m;VkImageView view;uint32_t levels;VkImageAspectFlags aspect;} Image;
typedef struct {float pos[4],uv[4];uint32_t joints[4];float weights[4];} Vertex;
typedef struct {float settings[4],tint[4];} Push;
static VkInstance instance;static VkPhysicalDevice physical;static VkDevice device;static VkQueue queue;
static VkCommandPool cmdpool;static VkCommandBuffer cb;static VkFence fence;
static VkPhysicalDeviceMemoryProperties memprops;static VkPhysicalDeviceProperties props;
static uint32_t family;
static uint32_t memory_type(uint32_t mask,VkMemoryPropertyFlags flags) {
    for(uint32_t i=0;i<memprops.memoryTypeCount;i++)if((mask&(1u<<i))&&(memprops.memoryTypes[i].propertyFlags&flags)==flags)return i;
    REQUIRE(0);return 0;
}
static Buffer buffer(VkDeviceSize size,VkBufferUsageFlags usage) {
    Buffer b={.size=size};
    VkBufferCreateInfo ci={.sType=VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO,.size=size,.usage=usage,.sharingMode=VK_SHARING_MODE_EXCLUSIVE};
    CHECK(vkCreateBuffer(device,&ci,NULL,&b.b));VkMemoryRequirements r;vkGetBufferMemoryRequirements(device,b.b,&r);
    VkMemoryAllocateInfo ai={.sType=VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,.allocationSize=r.size,.memoryTypeIndex=memory_type(r.memoryTypeBits,VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)};
    CHECK(vkAllocateMemory(device,&ai,NULL,&b.m));CHECK(vkBindBufferMemory(device,b.b,b.m,0));CHECK(vkMapMemory(device,b.m,0,VK_WHOLE_SIZE,0,&b.ptr));memset(b.ptr,0,(size_t)size);return b;
}
static void drop_buffer(Buffer b){vkDestroyBuffer(device,b.b,NULL);vkUnmapMemory(device,b.m);vkFreeMemory(device,b.m,NULL);}
static Image image(VkFormat fmt,uint32_t width,uint32_t height,uint32_t levels,VkImageUsageFlags usage,VkImageAspectFlags aspect) {
    Image im={.levels=levels,.aspect=aspect};
    VkImageCreateInfo ci={.sType=VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO,.imageType=VK_IMAGE_TYPE_2D,.format=fmt,.extent={width,height,1},.mipLevels=levels,.arrayLayers=1,.samples=VK_SAMPLE_COUNT_1_BIT,.tiling=VK_IMAGE_TILING_OPTIMAL,.usage=usage,.sharingMode=VK_SHARING_MODE_EXCLUSIVE,.initialLayout=VK_IMAGE_LAYOUT_UNDEFINED};
    CHECK(vkCreateImage(device,&ci,NULL,&im.im));VkMemoryRequirements r;vkGetImageMemoryRequirements(device,im.im,&r);
    VkMemoryAllocateInfo ai={.sType=VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,.allocationSize=r.size,.memoryTypeIndex=memory_type(r.memoryTypeBits,VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT)};
    CHECK(vkAllocateMemory(device,&ai,NULL,&im.m));CHECK(vkBindImageMemory(device,im.im,im.m,0));
    VkImageViewCreateInfo vi={.sType=VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO,.image=im.im,.viewType=VK_IMAGE_VIEW_TYPE_2D,.format=fmt,.subresourceRange={aspect,0,levels,0,1}};
    CHECK(vkCreateImageView(device,&vi,NULL,&im.view));return im;
}
static void drop_image(Image i){vkDestroyImageView(device,i.view,NULL);vkDestroyImage(device,i.im,NULL);vkFreeMemory(device,i.m,NULL);}
static void begin(void){CHECK(vkResetCommandBuffer(cb,0));VkCommandBufferBeginInfo bi={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};CHECK(vkBeginCommandBuffer(cb,&bi));}
static void finish(void){CHECK(vkEndCommandBuffer(cb));VkSubmitInfo si={.sType=VK_STRUCTURE_TYPE_SUBMIT_INFO,.commandBufferCount=1,.pCommandBuffers=&cb};CHECK(vkQueueSubmit(queue,1,&si,fence));CHECK(vkWaitForFences(device,1,&fence,VK_TRUE,10000000000ull));CHECK(vkResetFences(device,1,&fence));}
static void barrier(Image im,VkImageLayout from,VkImageLayout to,VkPipelineStageFlags src,VkPipelineStageFlags dst,VkAccessFlags sa,VkAccessFlags da){
    VkImageMemoryBarrier b={.sType=VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER,.srcAccessMask=sa,.dstAccessMask=da,.oldLayout=from,.newLayout=to,.srcQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED,.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED,.image=im.im,.subresourceRange={im.aspect,0,im.levels,0,1}};
    vkCmdPipelineBarrier(cb,src,dst,0,0,NULL,0,NULL,1,&b);
}
static VkShaderModule module(const uint32_t *code,size_t bytes){VkShaderModule m;VkShaderModuleCreateInfo ci={.sType=VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,.codeSize=bytes,.pCode=code};CHECK(vkCreateShaderModule(device,&ci,NULL,&m));return m;}
static void initialize(void){
    VkApplicationInfo app={.sType=VK_STRUCTURE_TYPE_APPLICATION_INFO,.pApplicationName="IndependentRenderOracle",.apiVersion=VK_API_VERSION_1_1};
    VkInstanceCreateInfo ic={.sType=VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,.pApplicationInfo=&app};CHECK(vkCreateInstance(&ic,NULL,&instance));
    uint32_t n=0;CHECK(vkEnumeratePhysicalDevices(instance,&n,NULL));REQUIRE(n>0&&n<16);VkPhysicalDevice ps[16];CHECK(vkEnumeratePhysicalDevices(instance,&n,ps));physical=ps[0];vkGetPhysicalDeviceProperties(physical,&props);vkGetPhysicalDeviceMemoryProperties(physical,&memprops);
    printf("DEVICE name=%s vendor=%x device=%x api=%u driver=%u pid=%d\n",props.deviceName,props.vendorID,props.deviceID,props.apiVersion,props.driverVersion,getpid());REQUIRE(props.vendorID==0x1002);
    VkPhysicalDeviceFeatures features;vkGetPhysicalDeviceFeatures(physical,&features);printf("FEATURE astc=%u etc2=%u vertexStores=%u storageAlignment=%llu uniformAlignment=%llu\n",features.textureCompressionASTC_LDR,features.textureCompressionETC2,features.vertexPipelineStoresAndAtomics,(unsigned long long)props.limits.minStorageBufferOffsetAlignment,(unsigned long long)props.limits.minUniformBufferOffsetAlignment);
    uint32_t nq=0;vkGetPhysicalDeviceQueueFamilyProperties(physical,&nq,NULL);REQUIRE(nq<32);VkQueueFamilyProperties q[32];vkGetPhysicalDeviceQueueFamilyProperties(physical,&nq,q);family=UINT32_MAX;
    for(uint32_t i=0;i<nq;i++)if((q[i].queueFlags&(VK_QUEUE_GRAPHICS_BIT|VK_QUEUE_COMPUTE_BIT))==(VK_QUEUE_GRAPHICS_BIT|VK_QUEUE_COMPUTE_BIT)){family=i;break;}REQUIRE(family!=UINT32_MAX);
    float priority=1;VkDeviceQueueCreateInfo qi={.sType=VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,.queueFamilyIndex=family,.queueCount=1,.pQueuePriorities=&priority};
    VkPhysicalDeviceFeatures enable={.textureCompressionASTC_LDR=features.textureCompressionASTC_LDR};
    VkDeviceCreateInfo di={.sType=VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,.queueCreateInfoCount=1,.pQueueCreateInfos=&qi,.pEnabledFeatures=&enable};CHECK(vkCreateDevice(physical,&di,NULL,&device));vkGetDeviceQueue(device,family,0,&queue);
    VkCommandPoolCreateInfo pi={.sType=VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,.flags=VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT,.queueFamilyIndex=family};CHECK(vkCreateCommandPool(device,&pi,NULL,&cmdpool));VkCommandBufferAllocateInfo ai={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,.commandPool=cmdpool,.level=VK_COMMAND_BUFFER_LEVEL_PRIMARY,.commandBufferCount=1};CHECK(vkAllocateCommandBuffers(device,&ai,&cb));VkFenceCreateInfo fi={.sType=VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};CHECK(vkCreateFence(device,&fi,NULL,&fence));
}
static const unsigned char colors[4][4]={{255,0,0,255},{0,255,0,255},{0,0,255,255},{255,255,255,255}};
static void write_file(const char *name,const void *data,size_t size){FILE *f=fopen(name,"wb");REQUIRE(f);REQUIRE(fwrite(data,1,size,f)==size);REQUIRE(fclose(f)==0);}
static uint64_t hash_bytes(const unsigned char *p,size_t n){uint64_t h=14695981039346656037ull;for(size_t i=0;i<n;i++){h^=p[i];h*=1099511628211ull;}return h;}
int main(int argc,char **argv){
    setvbuf(stdout,NULL,_IONBF,0);REQUIRE(argc==6);
    int astc=atoi(argv[1]),mode=atoi(argv[2]),lod=atoi(argv[3]),rounds=atoi(argv[4]);const char *prefix=argv[5];
    REQUIRE(astc>=0&&astc<=7&&mode>=0&&mode<=4&&lod>=0&&lod<=1&&rounds>0&&rounds<=100);
    printf("CASE astc=%d mode=%d lod=%d rounds=%d\n",astc,mode,lod,rounds);initialize();
    VkFormat formats[]={VK_FORMAT_R8G8B8A8_UNORM,VK_FORMAT_ASTC_4x4_UNORM_BLOCK,VK_FORMAT_ASTC_4x4_UNORM_BLOCK,VK_FORMAT_ASTC_6x6_UNORM_BLOCK,VK_FORMAT_ASTC_8x8_UNORM_BLOCK,VK_FORMAT_ASTC_4x4_UNORM_BLOCK,VK_FORMAT_ASTC_6x6_UNORM_BLOCK,VK_FORMAT_ASTC_8x8_UNORM_BLOCK};VkFormat tf=formats[astc];VkFormatProperties fp;vkGetPhysicalDeviceFormatProperties(physical,tf,&fp);REQUIRE(fp.optimalTilingFeatures&VK_FORMAT_FEATURE_SAMPLED_IMAGE_BIT);
    int mip0=getenv("ORACLE_MIP0")!=NULL;REQUIRE(!mip0||(astc>=2&&lod==1));
    uint32_t tw=astc>=5?257:8,th=astc>=5?259:8;
    Image tex=image(tf,mip0?tw/2:tw,mip0?th/2:th,mip0?1:2,VK_IMAGE_USAGE_TRANSFER_SRC_BIT|VK_IMAGE_USAGE_TRANSFER_DST_BIT|VK_IMAGE_USAGE_SAMPLED_BIT,VK_IMAGE_ASPECT_COLOR_BIT);
    Image color=image(VK_FORMAT_R8G8B8A8_UNORM,W,H,1,VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT|VK_IMAGE_USAGE_TRANSFER_SRC_BIT,VK_IMAGE_ASPECT_COLOR_BIT);
    Image depth=image(VK_FORMAT_D32_SFLOAT,W,H,1,VK_IMAGE_USAGE_DEPTH_STENCIL_ATTACHMENT_BIT,VK_IMAGE_ASPECT_DEPTH_BIT);
    Buffer staging=buffer(400000,VK_BUFFER_USAGE_TRANSFER_SRC_BIT),readback=buffer(W*H*4,VK_BUFFER_USAGE_TRANSFER_DST_BIT);
    unsigned char *upload=staging.ptr;
    const unsigned char *compressed[6][2]={{real4_0_compressed,real4_1_compressed},{real6_0_compressed,real6_1_compressed},{real8_0_compressed,real8_1_compressed},{large4_0_compressed,large4_1_compressed},{large6_0_compressed,large6_1_compressed},{large8_0_compressed,large8_1_compressed}};
    const unsigned char *reference_pixels[6][2]={{real4_0_reference,real4_1_reference},{real6_0_reference,real6_1_reference},{real8_0_reference,real8_1_reference},{large4_0_reference,large4_1_reference},{large6_0_reference,large6_1_reference},{large8_0_reference,large8_1_reference}};
    uint32_t blocks[]={4,4,4,6,8,4,6,8};uint32_t block=blocks[astc];
    uint32_t mipoffset=astc?((tw+block-1)/block)*((th+block-1)/block)*16:256;
    uint32_t mipsize=astc?(((tw/2)+block-1)/block)*(((th/2)+block-1)/block)*16:64;
    if(astc>=2){memcpy(upload,compressed[astc-2][0],mipoffset);memcpy(upload+mipoffset,compressed[astc-2][1],mipsize);}
    else if(astc){
        // Valid LDR void-extent ASTC blocks, independently specified solid colors.
        for(int b=0;b<5;b++){unsigned char *p=upload+b*16;memset(p,255,16);p[0]=0xfc;p[1]=0xfd;const unsigned char *c=colors[b<4?b:3];for(int j=0;j<4;j++){uint16_t v=(uint16_t)c[j]*257;p[8+j*2]=(unsigned char)v;p[9+j*2]=(unsigned char)(v>>8);}}
    }else{
        for(int y=0;y<8;y++)for(int x=0;x<8;x++)memcpy(upload+(y*8+x)*4,colors[(y/4)*2+x/4],4);
        memset(upload+256,255,64);
    }
    VkBufferImageCopy copies[2]={{.bufferOffset=0,.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1},.imageExtent={tw,th,1}},{.bufferOffset=mipoffset,.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,1,0,1},.imageExtent={tw/2,th/2,1}}};
    if(mip0){copies[0]=copies[1];copies[0].imageSubresource.mipLevel=0;}
    begin();barrier(tex,VK_IMAGE_LAYOUT_UNDEFINED,VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,VK_PIPELINE_STAGE_TRANSFER_BIT,0,VK_ACCESS_TRANSFER_WRITE_BIT);vkCmdCopyBufferToImage(cb,staging.b,tex.im,VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,mip0?1:2,copies);barrier(tex,VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_FRAGMENT_SHADER_BIT,VK_ACCESS_TRANSFER_WRITE_BIT,VK_ACCESS_SHADER_READ_BIT);finish();
    if(getenv("ORACLE_COPY_CHECK")){
        Buffer check=buffer(400000,VK_BUFFER_USAGE_TRANSFER_DST_BIT);begin();
        barrier(tex,VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_ACCESS_MEMORY_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT,VK_ACCESS_TRANSFER_READ_BIT);
        vkCmdCopyImageToBuffer(cb,tex.im,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,check.b,mip0?1:2,copies);
        barrier(tex,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_FRAGMENT_SHADER_BIT,VK_ACCESS_TRANSFER_READ_BIT,VK_ACCESS_SHADER_READ_BIT);
        VkMemoryBarrier hostbar={.sType=VK_STRUCTURE_TYPE_MEMORY_BARRIER,.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT,.dstAccessMask=VK_ACCESS_HOST_READ_BIT};vkCmdPipelineBarrier(cb,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&hostbar,0,NULL,0,NULL);finish();
        unsigned copybad=0;
        for(uint32_t region=0;region<(mip0?1u:2u);region++){
            uint32_t start=copies[region].bufferOffset;
            uint32_t size=(mip0||region==1)?mipsize:mipoffset;
            unsigned bad=0;uint32_t first=UINT32_MAX;
            for(uint32_t i=0;i<size;i++)if(((unsigned char*)check.ptr)[start+i]!=upload[start+i]){bad++;if(first==UINT32_MAX)first=i;}
            printf("COPY_REGION level=%u bytes=%u byte_errors=%u first_error=%u expected_hash=%016llx actual_hash=%016llx\n",
                   copies[region].imageSubresource.mipLevel,size,bad,first,
                   (unsigned long long)hash_bytes(upload+start,size),
                   (unsigned long long)hash_bytes((unsigned char*)check.ptr+start,size));
            copybad+=bad;
        }
        printf("COMPRESSED_ROUNDTRIP byte_errors=%u mip0_control=%d\n",copybad,mip0);REQUIRE(copybad==0);drop_buffer(check);
    }
    Vertex vertices[4]={{{-.5f,-.5f,0,1},{0,0,0,0},{0,1,0,0},{.25f,.75f,0,0}},{{.5f,-.5f,0,1},{1,0,0,0},{0,1,0,0},{.25f,.75f,0,0}},{{.5f,.5f,0,1},{1,1,0,0},{0,1,0,0},{.25f,.75f,0,0}},{{-.5f,.5f,0,1},{0,1,0,0},{0,1,0,0},{.25f,.75f,0,0}}};
    const uint16_t idx[6]={0,1,2,2,3,0};
    Buffer src=buffer(sizeof(vertices),VK_BUFFER_USAGE_VERTEX_BUFFER_BIT|VK_BUFFER_USAGE_STORAGE_BUFFER_BIT),indices=buffer(sizeof(idx),VK_BUFFER_USAGE_INDEX_BUFFER_BIT);
    memcpy(src.ptr,vertices,sizeof(vertices));memcpy(indices.ptr,idx,sizeof(idx));
    VkDeviceSize guard=props.limits.minStorageBufferOffsetAlignment;if(guard<256)guard=256;
    Buffer dst=buffer(guard+sizeof(vertices)+guard,VK_BUFFER_USAGE_VERTEX_BUFFER_BIT|VK_BUFFER_USAGE_STORAGE_BUFFER_BIT),indirect=buffer(sizeof(VkDrawIndexedIndirectCommand),VK_BUFFER_USAGE_STORAGE_BUFFER_BIT|VK_BUFFER_USAGE_INDIRECT_BUFFER_BIT);
    VkDeviceSize stride=props.limits.minUniformBufferOffsetAlignment;if(stride<128)stride=128;Buffer bones=buffer(stride*2,VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT);
    for(int set=0;set<2;set++)for(int j=0;j<2;j++){float *m=(float*)((char*)bones.ptr+stride*set)+j*16;for(int k=0;k<4;k++)m[k*5]=1;float sign=set?-1:1;m[12]=sign*(j?.25f:-.25f);}
    VkDescriptorSetLayoutBinding binds[5]={{.binding=0,.descriptorType=VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER,.descriptorCount=1,.stageFlags=VK_SHADER_STAGE_FRAGMENT_BIT},{.binding=1,.descriptorType=VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER_DYNAMIC,.descriptorCount=1,.stageFlags=VK_SHADER_STAGE_VERTEX_BIT|VK_SHADER_STAGE_COMPUTE_BIT},{.binding=2,.descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,.descriptorCount=1,.stageFlags=VK_SHADER_STAGE_COMPUTE_BIT},{.binding=3,.descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,.descriptorCount=1,.stageFlags=VK_SHADER_STAGE_COMPUTE_BIT},{.binding=4,.descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,.descriptorCount=1,.stageFlags=VK_SHADER_STAGE_COMPUTE_BIT}};
    VkDescriptorSetLayout sl;VkDescriptorSetLayoutCreateInfo slci={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO,.bindingCount=5,.pBindings=binds};CHECK(vkCreateDescriptorSetLayout(device,&slci,NULL,&sl));
    VkPushConstantRange pr={VK_SHADER_STAGE_VERTEX_BIT|VK_SHADER_STAGE_FRAGMENT_BIT,0,sizeof(Push)};VkPipelineLayout layout;VkPipelineLayoutCreateInfo lci={.sType=VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO,.setLayoutCount=1,.pSetLayouts=&sl,.pushConstantRangeCount=1,.pPushConstantRanges=&pr};CHECK(vkCreatePipelineLayout(device,&lci,NULL,&layout));
    VkDescriptorPoolSize sizes[3]={{VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER,1},{VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER_DYNAMIC,1},{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,3}};VkDescriptorPool pool;VkDescriptorPoolCreateInfo dpci={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO,.maxSets=1,.poolSizeCount=3,.pPoolSizes=sizes};CHECK(vkCreateDescriptorPool(device,&dpci,NULL,&pool));VkDescriptorSet ds;VkDescriptorSetAllocateInfo dsai={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO,.descriptorPool=pool,.descriptorSetCount=1,.pSetLayouts=&sl};CHECK(vkAllocateDescriptorSets(device,&dsai,&ds));
    VkSampler sampler;VkSamplerCreateInfo sci={.sType=VK_STRUCTURE_TYPE_SAMPLER_CREATE_INFO,.magFilter=VK_FILTER_NEAREST,.minFilter=VK_FILTER_NEAREST,.mipmapMode=VK_SAMPLER_MIPMAP_MODE_NEAREST,.addressModeU=VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE,.addressModeV=VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE,.addressModeW=VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE,.maxLod=1};CHECK(vkCreateSampler(device,&sci,NULL,&sampler));
    VkDescriptorImageInfo ii={sampler,tex.view,VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL};VkDescriptorBufferInfo infos[4]={{bones.b,0,128},{src.b,0,sizeof(vertices)},{dst.b,guard,sizeof(vertices)},{indirect.b,0,sizeof(VkDrawIndexedIndirectCommand)}};
    VkWriteDescriptorSet writes[5];memset(writes,0,sizeof(writes));for(int i=0;i<5;i++){writes[i].sType=VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET;writes[i].dstSet=ds;writes[i].dstBinding=i;writes[i].descriptorCount=1;writes[i].descriptorType=binds[i].descriptorType;if(i)writes[i].pBufferInfo=&infos[i-1];else writes[i].pImageInfo=&ii;}vkUpdateDescriptorSets(device,5,writes,0,NULL);
    VkAttachmentDescription attachments[2]={{.format=VK_FORMAT_R8G8B8A8_UNORM,.samples=VK_SAMPLE_COUNT_1_BIT,.loadOp=VK_ATTACHMENT_LOAD_OP_CLEAR,.storeOp=VK_ATTACHMENT_STORE_OP_STORE,.stencilLoadOp=VK_ATTACHMENT_LOAD_OP_DONT_CARE,.stencilStoreOp=VK_ATTACHMENT_STORE_OP_DONT_CARE,.initialLayout=VK_IMAGE_LAYOUT_UNDEFINED,.finalLayout=VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL},{.format=VK_FORMAT_D32_SFLOAT,.samples=VK_SAMPLE_COUNT_1_BIT,.loadOp=VK_ATTACHMENT_LOAD_OP_CLEAR,.storeOp=VK_ATTACHMENT_STORE_OP_DONT_CARE,.stencilLoadOp=VK_ATTACHMENT_LOAD_OP_DONT_CARE,.stencilStoreOp=VK_ATTACHMENT_STORE_OP_DONT_CARE,.initialLayout=VK_IMAGE_LAYOUT_UNDEFINED,.finalLayout=VK_IMAGE_LAYOUT_DEPTH_STENCIL_ATTACHMENT_OPTIMAL}};
    VkAttachmentReference ar={0,VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL},dr={1,VK_IMAGE_LAYOUT_DEPTH_STENCIL_ATTACHMENT_OPTIMAL};VkSubpassDescription sub={.pipelineBindPoint=VK_PIPELINE_BIND_POINT_GRAPHICS,.colorAttachmentCount=1,.pColorAttachments=&ar,.pDepthStencilAttachment=&dr};
    VkSubpassDependency dep={.srcSubpass=VK_SUBPASS_EXTERNAL,.dstSubpass=0,.srcStageMask=VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,.dstStageMask=VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT|VK_PIPELINE_STAGE_EARLY_FRAGMENT_TESTS_BIT|VK_PIPELINE_STAGE_LATE_FRAGMENT_TESTS_BIT,.srcAccessMask=VK_ACCESS_MEMORY_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT,.dstAccessMask=VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT|VK_ACCESS_DEPTH_STENCIL_ATTACHMENT_WRITE_BIT};VkRenderPass pass;VkRenderPassCreateInfo rpci={.sType=VK_STRUCTURE_TYPE_RENDER_PASS_CREATE_INFO,.attachmentCount=2,.pAttachments=attachments,.subpassCount=1,.pSubpasses=&sub,.dependencyCount=1,.pDependencies=&dep};CHECK(vkCreateRenderPass(device,&rpci,NULL,&pass));VkImageView views[2]={color.view,depth.view};VkFramebuffer fb;VkFramebufferCreateInfo fci={.sType=VK_STRUCTURE_TYPE_FRAMEBUFFER_CREATE_INFO,.renderPass=pass,.attachmentCount=2,.pAttachments=views,.width=W,.height=H,.layers=1};CHECK(vkCreateFramebuffer(device,&fci,NULL,&fb));
    VkShaderModule vs=module(vert,sizeof(vert)),fs=module(frag,sizeof(frag)),cs=module(comp,sizeof(comp));
    VkPipelineShaderStageCreateInfo stages[2]={{.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,.stage=VK_SHADER_STAGE_VERTEX_BIT,.module=vs,.pName="main"},{.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,.stage=VK_SHADER_STAGE_FRAGMENT_BIT,.module=fs,.pName="main"}};
    VkVertexInputBindingDescription vb={0,sizeof(Vertex),VK_VERTEX_INPUT_RATE_VERTEX};VkVertexInputAttributeDescription va[4]={{0,0,VK_FORMAT_R32G32B32A32_SFLOAT,offsetof(Vertex,pos)},{1,0,VK_FORMAT_R32G32B32A32_SFLOAT,offsetof(Vertex,uv)},{2,0,VK_FORMAT_R32G32B32A32_UINT,offsetof(Vertex,joints)},{3,0,VK_FORMAT_R32G32B32A32_SFLOAT,offsetof(Vertex,weights)}};
    VkPipelineVertexInputStateCreateInfo vi={.sType=VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO,.vertexBindingDescriptionCount=1,.pVertexBindingDescriptions=&vb,.vertexAttributeDescriptionCount=4,.pVertexAttributeDescriptions=va};VkPipelineInputAssemblyStateCreateInfo ia={.sType=VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO,.topology=VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST};VkViewport vp={0,0,W,H,0,1};VkRect2D sc={{0,0},{W,H}};VkPipelineViewportStateCreateInfo vpi={.sType=VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO,.viewportCount=1,.pViewports=&vp,.scissorCount=1,.pScissors=&sc};VkPipelineRasterizationStateCreateInfo rs={.sType=VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO,.polygonMode=VK_POLYGON_MODE_FILL,.cullMode=VK_CULL_MODE_NONE,.frontFace=VK_FRONT_FACE_COUNTER_CLOCKWISE,.lineWidth=1};VkPipelineMultisampleStateCreateInfo ms={.sType=VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO,.rasterizationSamples=VK_SAMPLE_COUNT_1_BIT};VkPipelineDepthStencilStateCreateInfo dss={.sType=VK_STRUCTURE_TYPE_PIPELINE_DEPTH_STENCIL_STATE_CREATE_INFO,.depthTestEnable=VK_TRUE,.depthWriteEnable=VK_TRUE,.depthCompareOp=VK_COMPARE_OP_LESS};VkPipelineColorBlendAttachmentState ba={.colorWriteMask=15};VkPipelineColorBlendStateCreateInfo bs={.sType=VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO,.attachmentCount=1,.pAttachments=&ba};
    char path[512];snprintf(path,sizeof(path),"%s.cache",prefix);FILE *cf=fopen(path,"rb");void *cachedata=NULL;size_t cachebytes=0;if(cf){REQUIRE(fseek(cf,0,SEEK_END)==0);long len=ftell(cf);REQUIRE(len>=0&&len<16*1024*1024);cachebytes=(size_t)len;rewind(cf);cachedata=malloc(cachebytes);REQUIRE(cachedata);REQUIRE(fread(cachedata,1,cachebytes,cf)==cachebytes);fclose(cf);}VkPipelineCache cache;VkPipelineCacheCreateInfo pci={.sType=VK_STRUCTURE_TYPE_PIPELINE_CACHE_CREATE_INFO,.initialDataSize=cachebytes,.pInitialData=cachedata};CHECK(vkCreatePipelineCache(device,&pci,NULL,&cache));free(cachedata);printf("CACHE initial_bytes=%zu\n",cachebytes);
    VkGraphicsPipelineCreateInfo gpci={.sType=VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO,.stageCount=2,.pStages=stages,.pVertexInputState=&vi,.pInputAssemblyState=&ia,.pViewportState=&vpi,.pRasterizationState=&rs,.pMultisampleState=&ms,.pDepthStencilState=&dss,.pColorBlendState=&bs,.layout=layout,.renderPass=pass};VkPipeline graphics,compute;CHECK(vkCreateGraphicsPipelines(device,cache,1,&gpci,NULL,&graphics));VkComputePipelineCreateInfo cpci={.sType=VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO,.stage={.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,.stage=VK_SHADER_STAGE_COMPUTE_BIT,.module=cs,.pName="main"},.layout=layout};CHECK(vkCreateComputePipelines(device,cache,1,&cpci,NULL,&compute));
    PFN_vkCmdDrawIndexed draw=(PFN_vkCmdDrawIndexed)vkGetDeviceProcAddr(device,"vkCmdDrawIndexed");PFN_vkCmdDrawIndexedIndirect draw_indirect=(PFN_vkCmdDrawIndexedIndirect)vkGetDeviceProcAddr(device,"vkCmdDrawIndexedIndirect");REQUIRE(draw&&draw_indirect);
    unsigned failures=0;
    for(int round=0;round<rounds;round++){
        uint32_t offset=(uint32_t)(stride*(round%2));int shift=mode>=2?(round%2?-8:8):0;
        memset(dst.ptr,0xa5,(size_t)dst.size);memset(indirect.ptr,0,sizeof(VkDrawIndexedIndirectCommand));memset(readback.ptr,0xcc,W*H*4);
        begin();
        if(mode>=3){
            vkCmdBindPipeline(cb,VK_PIPELINE_BIND_POINT_COMPUTE,compute);vkCmdBindDescriptorSets(cb,VK_PIPELINE_BIND_POINT_COMPUTE,layout,0,1,&ds,1,&offset);vkCmdDispatch(cb,1,1,1);
            VkMemoryBarrier mb={.sType=VK_STRUCTURE_TYPE_MEMORY_BARRIER,.srcAccessMask=VK_ACCESS_SHADER_WRITE_BIT,.dstAccessMask=VK_ACCESS_VERTEX_ATTRIBUTE_READ_BIT|VK_ACCESS_INDIRECT_COMMAND_READ_BIT|VK_ACCESS_HOST_READ_BIT};vkCmdPipelineBarrier(cb,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,VK_PIPELINE_STAGE_VERTEX_INPUT_BIT|VK_PIPELINE_STAGE_DRAW_INDIRECT_BIT|VK_PIPELINE_STAGE_HOST_BIT,0,1,&mb,0,NULL,0,NULL);
        }
        VkClearValue clears[2]={{{{0,0,0,1}}},{.depthStencil={1,0}}};VkRenderPassBeginInfo rbi={.sType=VK_STRUCTURE_TYPE_RENDER_PASS_BEGIN_INFO,.renderPass=pass,.framebuffer=fb,.renderArea={{0,0},{W,H}},.clearValueCount=2,.pClearValues=clears};vkCmdBeginRenderPass(cb,&rbi,VK_SUBPASS_CONTENTS_INLINE);vkCmdBindPipeline(cb,VK_PIPELINE_BIND_POINT_GRAPHICS,graphics);vkCmdBindDescriptorSets(cb,VK_PIPELINE_BIND_POINT_GRAPHICS,layout,0,1,&ds,1,&offset);VkBuffer vbuf=mode>=3?dst.b:src.b;VkDeviceSize voffset=mode>=3?guard:0;vkCmdBindVertexBuffers(cb,0,1,&vbuf,&voffset);vkCmdBindIndexBuffer(cb,indices.b,0,VK_INDEX_TYPE_UINT16);
        Push push={{.25f,1,mode==2?1:0,(float)(mip0?0:lod)+(getenv("ORACLE_TEXEL_FETCH")?3:1)},{1,1,1,1}};vkCmdPushConstants(cb,layout,pr.stageFlags,0,sizeof(push),&push);
        if(mode==4)draw_indirect(cb,indirect.b,0,1,sizeof(VkDrawIndexedIndirectCommand));else draw(cb,6,1,0,0,0);
        if(mode>=1){vbuf=src.b;voffset=0;vkCmdBindVertexBuffers(cb,0,1,&vbuf,&voffset);push=(Push){{.75f,1.5f,0,0},{0,0,1,1}};vkCmdPushConstants(cb,layout,pr.stageFlags,0,sizeof(push),&push);draw(cb,6,1,0,0,0);}
        vkCmdEndRenderPass(cb);barrier(color,VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT,VK_ACCESS_TRANSFER_READ_BIT);VkBufferImageCopy copy={.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1},.imageExtent={W,H,1}};vkCmdCopyImageToBuffer(cb,color.im,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,readback.b,1,&copy);VkMemoryBarrier mb={.sType=VK_STRUCTURE_TYPE_MEMORY_BARRIER,.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT,.dstAccessMask=VK_ACCESS_HOST_READ_BIT};vkCmdPipelineBarrier(cb,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&mb,0,NULL,0,NULL);finish();
        unsigned bad=0;int firstx=-1;unsigned char expected[W*H*4];
        for(int y=0;y<H;y++)for(int x=0;x<W;x++){
            unsigned char *e=expected+(y*W+x)*4;e[0]=e[1]=e[2]=0;e[3]=255;
            if(mode>=1&&x>=16&&x<112&&y>=16&&y<112)e[2]=255;
            if(x>=32+shift&&x<96+shift&&y>=32&&y<96){
                if(astc>=2){int width=(int)(tw>>lod),height=(int)(th>>lod);int tx=((2*(x-32-shift)+1)*width)/128,ty=((2*(y-32)+1)*height)/128;memcpy(e,reference_pixels[astc-2][lod]+(ty*width+tx)*4,4);}
                else memcpy(e,colors[lod?3:((y>=64)?2:0)+(x>=64+shift)],4);
            }
            unsigned char *got=(unsigned char*)readback.ptr+(y*W+x)*4;
            int mismatch=0;for(int c=0;c<4;c++)if(abs((int)got[c]-(int)e[c])>(astc>=2?1:0))mismatch=1;
            if(mismatch){bad++;if(firstx<0){firstx=x;printf("MISMATCH x=%d y=%d actual=%u,%u,%u,%u expected=%u,%u,%u,%u\n",x,y,got[0],got[1],got[2],got[3],e[0],e[1],e[2],e[3]);}}
        }
        unsigned cbad=0;
        if(mode>=3){Vertex reference[4];memcpy(reference,vertices,sizeof(reference));for(int i=0;i<4;i++)reference[i].pos[0]+=(float)shift/64;cbad+=(memcmp((char*)dst.ptr+guard,reference,sizeof(reference))!=0);VkDrawIndexedIndirectCommand cmd={6,1,0,0,0};cbad+=(memcmp(indirect.ptr,&cmd,sizeof(cmd))!=0);for(VkDeviceSize i=0;i<guard;i++)if(((unsigned char*)dst.ptr)[i]!=0xa5||((unsigned char*)dst.ptr)[guard+sizeof(vertices)+i]!=0xa5){cbad++;break;}}
        printf("ROUND %d pixel_errors=%u compute_or_guard_errors=%u hash=%016llx\n",round,bad,cbad,(unsigned long long)hash_bytes(readback.ptr,W*H*4));failures+=bad+cbad;
        if(bad||cbad||round==rounds-1){snprintf(path,sizeof(path),"%s-%d.rgba",prefix,round);write_file(path,readback.ptr,W*H*4);snprintf(path,sizeof(path),"%s-%d.expected.rgba",prefix,round);write_file(path,expected,W*H*4);}
    }
    CHECK(vkGetPipelineCacheData(device,cache,&cachebytes,NULL));cachedata=malloc(cachebytes);REQUIRE(cachedata);CHECK(vkGetPipelineCacheData(device,cache,&cachebytes,cachedata));snprintf(path,sizeof(path),"%s.cache",prefix);write_file(path,cachedata,cachebytes);free(cachedata);
    CHECK(vkDeviceWaitIdle(device));vkDestroyPipeline(device,graphics,NULL);vkDestroyPipeline(device,compute,NULL);vkDestroyPipelineCache(device,cache,NULL);vkDestroyShaderModule(device,vs,NULL);vkDestroyShaderModule(device,fs,NULL);vkDestroyShaderModule(device,cs,NULL);vkDestroyFramebuffer(device,fb,NULL);vkDestroyRenderPass(device,pass,NULL);vkDestroyDescriptorPool(device,pool,NULL);vkDestroySampler(device,sampler,NULL);vkDestroyPipelineLayout(device,layout,NULL);vkDestroyDescriptorSetLayout(device,sl,NULL);
    drop_buffer(staging);drop_buffer(readback);drop_buffer(src);drop_buffer(indices);drop_buffer(dst);drop_buffer(indirect);drop_buffer(bones);drop_image(tex);drop_image(color);drop_image(depth);vkDestroyFence(device,fence,NULL);vkDestroyCommandPool(device,cmdpool,NULL);vkDestroyDevice(device,NULL);vkDestroyInstance(instance,NULL);
    printf("%s total_errors=%u teardown=complete\n",failures?"FAIL":"PASS",failures);return failures?1:0;
}
