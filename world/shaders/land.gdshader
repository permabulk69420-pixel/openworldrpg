shader_type spatial;
render_mode unshaded, fog_disabled;
// The same ground further off: its colour and light come from one picture of the whole region.
#include "light.gdshaderinc"
uniform sampler2D picture : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D light : filter_linear_mipmap, repeat_disable;
uniform float across = 512.;
varying vec3 up;
varying vec4 mist;

void vertex() {
    vec3 at = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
    up = NORMAL;
    UV = at.xz / across + .5;
    mist = air(at, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
}

void fragment() {
    vec2 s = texture(light, UV).rg;
    vec3 c = texture(picture, UV).rgb * .92 * lit(normalize(up), s.r, s.g, 0.);
    ALBEDO = seen(mix(c, mist.rgb, mist.a));
}
