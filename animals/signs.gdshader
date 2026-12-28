shader_type spatial;
render_mode unshaded, fog_disabled, blend_mix, depth_draw_never, cull_disabled;
// Feathers, old blood and paw prints on the ground. Each knows the light of its place.
#include "res://world/shaders/light.gdshaderinc"
uniform sampler2D shapes : source_color, filter_linear_mipmap, repeat_disable;
varying flat float which;
varying vec3 shade;
varying vec4 mist;

void vertex() {
    which = floor(INSTANCE_CUSTOM.x * 3.99);
    shade = COLOR.rgb;
    mist = air((MODEL_MATRIX * vec4(VERTEX, 1.)).xyz, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
}

void fragment() {
    vec4 k = texture(shapes, (clamp(UV, .015, .985) + vec2(mod(which, 2.), floor(which / 2.))) * .5, -.8);
    k.rgb *= which > 1.5 ? .38 : 1.;
    vec3 n = vec3(0., 1., 0.);
    vec3 c = k.rgb * (lit(n, shade.x, shade.y, .1) + by_lamps(n, shade.z) + by_torch(n, HERE));
    ALBEDO = seen(mix(c, mist.rgb, mist.a));
    ALPHA = min(1., k.a * (which > 1.5 ? 1.5 : 1.1));
}
