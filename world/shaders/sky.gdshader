shader_type sky;
#include "light.gdshaderinc"
uniform sampler2D picture : source_color, filter_linear, repeat_enable;

void sky() {
    float up = asin(clamp(EYEDIR.y, -1., 1.));
    // The picture runs from 5.4 degrees under the horizon to straight up.
    vec2 uv = vec2(atan(EYEDIR.x, -EYEDIR.z) / TAU + .5, 1. - (up / PI + .03) / .53);
    vec3 c = texture(picture, vec2(uv.x, clamp(uv.y, .001, .999))).rgb;
    float low = exp(-max(0., EYEDIR.y) * 9.);
    float glow = pow(max(0., dot(EYEDIR, sun_way)), 6.);
    c = mix(c, seen_by(haze.rgb * (1. + 1.1 * glow)), low * .75);
    float disc = max(0., dot(EYEDIR, sun_way));
    c += sun_light * (pow(disc, 900.) * .6 + pow(disc, 40.) * .07);
    COLOR = c * dim;
}
