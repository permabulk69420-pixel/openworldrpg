shader_type spatial;
render_mode unshaded, fog_disabled, blend_mix, depth_draw_never, cull_disabled, world_vertex_coords;
// Chimney smoke for the whole town in one draw. Each puff rises from its own chimney for ever. INSTANCE_CUSTOM is where
// in its life it starts, how thick it is, how blue, and how fast it goes.
#include "light.gdshaderinc"
uniform sampler2D puff : filter_linear_mipmap, repeat_disable;
varying vec3 shade;
varying float thick;
varying vec4 mist;

void vertex() {
    float age = fract(TIME * .05 * INSTANCE_CUSTOM.w + INSTANCE_CUSTOM.x);
    vec3 foot = MODEL_MATRIX[3].xyz;
    float gust = sin(TIME * .37 + foot.x * .045 + foot.z * .03);
    // The wind takes it once it is clear of the roof.
    vec3 p = foot + vec3(.92, 0., -.38) * (age * 1.2 + age * age * 11.) * (.8 + .35 * gust) + vec3(0., age * (8.5 - 2.6 * age), 0.);
    p += vec3(sin(TIME * .8 + INSTANCE_CUSTOM.x * 40.), 0., cos(TIME * .63 + INSTANCE_CUSTOM.x * 31.)) * age * .5;
    vec3 eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
    vec3 to = normalize(eye - p);
    vec3 side = normalize(cross(vec3(0., 1., 0.), to));
    vec3 high = cross(to, side);
    float turn = INSTANCE_CUSTOM.x * 50. + age * 1.6;
    vec2 c = mat2(vec2(cos(turn), sin(turn)), vec2(-sin(turn), cos(turn))) * (VERTEX.xy - foot.xy);
    float size = mix(.42, 3.4, pow(age, .8));
    p += (side * c.x + high * c.y) * size;
    thick = smoothstep(0., .07, age) * pow(1. - age, 1.3) * INSTANCE_CUSTOM.y * 1.25;
    float d = dot(normalize(side * c.x + high * c.y + to * .6), sun_way);
    vec3 grey = mix(vec3(.50, .49, .48), vec3(.36, .42, .62), INSTANCE_CUSTOM.z);
    // It takes on the colour of the air it hangs in.
    shade = grey * (sky_light * .55 + sun_light * (.14 + .20 * max(d, 0.))) + haze.rgb * .42;
    mist = air(p, eye);
    VERTEX = p;
}

void fragment() {
    ALPHA = texture(puff, UV).r * thick;
    ALBEDO = seen(mix(shade, mist.rgb, mist.a));
}
