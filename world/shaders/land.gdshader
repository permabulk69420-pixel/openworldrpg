shader_type spatial;
render_mode unshaded, fog_disabled;
// The same ground further off: its colour and light come from one picture of the whole region.
#include "light.gdshaderinc"
uniform sampler2D picture : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D light : filter_linear_mipmap, repeat_disable;
uniform sampler2D light2 : filter_linear_mipmap, repeat_disable;
uniform sampler2DArray paint : source_color, filter_linear_mipmap, repeat_enable;
uniform vec4 region = vec4(-256., -256., 512., 512.); // corner and size
varying vec3 up;
varying vec2 at_;
varying vec4 mist;

void vertex() {
    vec3 at = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
    up = NORMAL;
    at_ = at.xz;
    UV = (at.xz - region.xy) / region.zw;
    mist = air(at, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
}

void fragment() {
    vec4 s = texture(light, UV);
    vec4 z = texture(light2, UV);
    // Tufts and hollows, at two sizes.
    float rough = texture(paint, vec3(at_ * .093, 6.)).a * .7 + texture(paint, vec3(at_.yx * .021, 6.)).a * .5;
    vec3 c = texture(picture, UV).rgb * .72 * (.52 + .8 * rough) * (lit(normalize(up), sun_in(s, z), s.a, 0.) + by_lamps(vec3(0., 1., 0.), z.b));
    ALBEDO = seen(mix(c, mist.rgb, mist.a));
}
