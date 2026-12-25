shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled, alpha_to_coverage;
// Needles, ferns and grass: cut-out cards lit at their corners. The engine does the last step to the screen itself, or
// SpaceWarp could not tell how far they moved.
#include "light.gdshaderinc"
#include "thing.gdshaderinc"
uniform sampler2D albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float thin = .55;
uniform float give = .35; // metres the tips move
uniform float lie = 0.; // how far low plants shade like the ground they cover
uniform vec3 tint = vec3(1.);
varying vec3 glow;
varying vec4 mist;

void vertex() {
    vec3 at = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
    vec3 swing = blow(at, COLOR.g, COLOR.b, give);
    at += swing;
    vec3 n = normalize(mat3(MODEL_MATRIX) * NORMAL);
    n = normalize(mix(n, normalize(MODEL_MATRIX[1].xyz), lie));
    float sun = sun_at(suns_of(INSTANCE_CUSTOM), VERTEX);
    float sky = sky_at(COLOR.a, COLOR.r, VERTEX);
    float tone = .82 + .36 * fract(COLOR.b * 7.31);
    vec3 eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
    // Leaves catch fire when the sun is behind them.
    float behind = pow(max(0., dot(normalize(at - eye), sun_way)), 4.);
    glow = (lit(n, sun * (.35 + .65 * COLOR.r), sky, thin) + sun_light * sun * behind * thin * vec3(.5, .6, .34) + by_lamps(n, sun_at(lamps_of(INSTANCE_CUSTOM), VERTEX)) + by_torch(n, at) * (.45 + .55 * COLOR.r)) * tone * tint;
    mist = air(at, eye);
    // The swing as the plant itself sees it: its three axes are square to each other, but not always as long.
    mat3 own = mat3(MODEL_MATRIX);
    VERTEX += vec3(dot(swing, own[0]) / dot(own[0], own[0]), dot(swing, own[1]) / dot(own[1], own[1]), dot(swing, own[2]) / dot(own[2], own[2]));
}

void fragment() {
    vec4 t = texture(albedo, UV);
    // Far away the mipmaps thin the leaves out. Ask for less there.
    float away = clamp(-VERTEX.z / 70., 0., 1.);
    ALPHA = t.a;
    ALPHA_SCISSOR_THRESHOLD = mix(.42, .2, away);
    ALPHA_ANTIALIASING_EDGE = .3;
    ALPHA_TEXTURE_COORDINATE = UV * vec2(textureSize(albedo, 0));
    ALBEDO = seen(mix(t.rgb * glow, mist.rgb, mist.a));
}
