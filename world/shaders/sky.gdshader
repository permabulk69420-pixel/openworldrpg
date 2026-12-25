shader_type sky;
#include "light.gdshaderinc"
#include "above.gdshaderinc"
global uniform vec3 disc_way; // where the sun itself is
global uniform vec3 disc_light;
global uniform vec4 moon_way; // the same for the moon, and how bright it is
uniform sampler2D moon : source_color, filter_linear_mipmap, repeat_disable;
const float BIG = .021; // half the moon's width, a good deal more than in life, as it seems to be

void sky() {
    vec2 turn = angles(EYEDIR);
    vec3 c = sky_at_(turn);
    if (EYEDIR.y < .5) {
        float low = exp(-max(0., EYEDIR.y) * 9.);
        float glow = pow(max(0., dot(EYEDIR, sun_way)), 6.);
        c = mix(c, seen_by(haze.rgb * (1. + 1.1 * glow)), low * .7);
    }
    float disc = dot(EYEDIR, disc_way);
    if (disc > .8) {
        c += disc_light * (pow(disc, 900.) * .6 + pow(disc, 40.) * .07);
    }
    disc = dot(EYEDIR, moon_way.xyz);
    if (moon_way.w > 0. && disc > .85) {
        c += vec3(.62, .76, 1.) * moon_way.w * (pow(disc, 1400.) * .16 + pow(disc, 50.) * .035);
        if (disc > .99) {
            vec3 side = normalize(cross(moon_way.xyz, vec3(0., 1., 0.)));
            vec2 on = vec2(dot(EYEDIR, side), -dot(EYEDIR, cross(side, moon_way.xyz))) / (BIG * 2.06) + .5;
            vec4 face = textureLod(moon, on, 1.5) * step(abs(on.x - .5), .5) * step(abs(on.y - .5), .5);
            c = mix(c, c * .6 + face.rgb * vec3(1.25, 1.22, 1.12), face.a * moon_way.w);
        }
    }
    // A dark sky has few shades to it. A little grain hides the steps between them.
    float grain = fract(52.9829189 * fract(dot(FRAGCOORD.xy, vec2(.06711056, .00583715)))) - .5;
    COLOR = (c + grain * .0045) * dim;
}
