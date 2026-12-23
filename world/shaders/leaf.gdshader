shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled, alpha_to_coverage, skip_vertex_transform;
// Needles, ferns and grass: cut-out cards lit at their corners.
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
    at += blow(at, COLOR.g, COLOR.b, give);
    vec3 n = normalize(mat3(MODEL_MATRIX) * NORMAL);
    n = normalize(mix(n, normalize(MODEL_MATRIX[1].xyz), lie));
    float sun = sun_at(INSTANCE_CUSTOM, VERTEX);
    float sky = sky_at(COLOR.a, COLOR.r, VERTEX);
    float tone = .82 + .36 * fract(COLOR.b * 7.31);
    vec3 eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
    // Leaves catch fire when the sun is behind them.
    float behind = pow(max(0., dot(normalize(at - eye), sun_way)), 4.);
    glow = (lit(n, sun * (.35 + .65 * COLOR.r), sky, thin) + sun_light * sun * behind * thin * vec3(.5, .6, .34)) * tone * tint;
    mist = air(at, eye);
    VERTEX = (VIEW_MATRIX * vec4(at, 1.)).xyz;
    NORMAL = (VIEW_MATRIX * vec4(n, 0.)).xyz;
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
