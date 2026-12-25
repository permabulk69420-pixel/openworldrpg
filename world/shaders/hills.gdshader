shader_type spatial;
render_mode unshaded, fog_disabled;
// Hills and mountains that are only seen from afar: forest, then rock, then snow. COLOR and UV.x are the five suns. The
// first and the last light of the day is on them when the valley has none.
#include "light.gdshaderinc"
#include "wood.gdshaderinc"
global uniform vec3 peaks; // the colour of the sun up there
uniform sampler2DArray paint : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 forest : source_color = vec3(.16, .21, .11);
uniform float treeline = 330.;
uniform float snowline = 560.;
varying vec3 at;
varying vec3 up;
varying float sun;
varying vec4 mist;

void vertex() {
    VERTEX.y += rise(VERTEX.xz);
    at = VERTEX;
    up = NORMAL;
    sun = sun_in(COLOR, vec4(COLOR.a, UV.x, 0., 0.));
    mist = air(at, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
}

void fragment() {
    vec3 n = normalize(up);
    vec4 a = texture(paint, vec3(at.xz * .0045, 5.));
    vec4 b = texture(paint, vec3((at.xz + at.y) * .021, 5.));
    vec4 trees = texture(paint, vec3(at.xz * .031, 1.));
    float ragged = (a.a - .5) * 1.4 + (b.a - .5);
    vec3 rock = mix(a.rgb, b.rgb, .5);
    rock = mix(vec3(dot(rock, vec3(.33))), rock, .45) * vec3(.80, .82, .88);
    // Looking down through the crowns: dark gaps between the tops.
    vec3 wood = forest * (.45 + 1.1 * trees.a * trees.a + .4 * a.a);
    float bare = smoothstep(-40., 60., at.y - treeline + ragged * 130. + (1. - n.y) * 260.);
    bare = max(bare, smoothstep(.74, .62, n.y + ragged * .10));
    vec3 c = mix(wood, rock, bare);
    float snow = smoothstep(-20., 50., at.y - snowline + ragged * 260. - smoothstep(.12, .5, 1. - n.y) * 620.);
    c = mix(c, vec3(.78, .82, .88), snow);
    n = normalize(n + vec3(b.r - b.g, 0., a.g - a.r) * bare * 2.);
    c *= lit_by(n, sun, .92, 0., sun_way, peaks, sky_light, side_light, ground_light);
    ALBEDO = seen(mix(c, mist.rgb, mist.a));
}
