shader_type spatial;
render_mode unshaded, fog_disabled, blend_mix, depth_draw_never, shadows_disabled;
// The dark under what stands about in a room.
varying flat float much;

void vertex() {
    much = INSTANCE_CUSTOM.x;
}

void fragment() {
    float r = length(UV - .5) * 2.;
    ALBEDO = vec3(.02, .012, .006);
    ALPHA = much * pow(smoothstep(1., .42, r), 1.3);
}
