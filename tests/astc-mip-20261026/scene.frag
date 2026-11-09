#version 450
layout(set=0,binding=0) uniform sampler2D tex;
layout(push_constant) uniform Params { vec4 settings; vec4 tint; } p;
layout(location=0) in vec2 uv;
layout(location=0) out vec4 color;
void main() { if(p.settings.w>2.5){int lod=int(p.settings.w-3.0);ivec2 sz=textureSize(tex,lod);ivec2 coord=ivec2(floor(uv*vec2(sz)));color=texelFetch(tex,coord,lod)*p.tint;return;} color=(p.settings.w>0.5 ? textureLod(tex,uv,p.settings.w-1.0) : vec4(1))*p.tint; }
