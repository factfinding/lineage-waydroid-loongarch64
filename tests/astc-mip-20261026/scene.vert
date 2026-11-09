#version 450
layout(location=0) in vec4 position;
layout(location=1) in vec4 texcoord;
layout(location=2) in uvec4 joints;
layout(location=3) in vec4 weights;
layout(set=0,binding=1,std140) uniform Bones { mat4 bone[2]; } bones;
layout(push_constant) uniform Params { vec4 settings; vec4 tint; } p;
layout(location=0) out vec2 uv;
void main() {
    vec4 v=position;
    if(p.settings.z>0.5)
        v=(bones.bone[joints.x]*position)*weights.x+(bones.bone[joints.y]*position)*weights.y;
    gl_Position=vec4(v.xy*p.settings.y,p.settings.x,1.0);
    uv=texcoord.xy;
}
