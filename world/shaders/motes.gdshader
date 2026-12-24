shader_type spatial;
render_mode unshaded, fog_disabled, blend_add, depth_draw_never, cull_disabled, world_vertex_coords;
global uniform float dim; // see light.gdshaderinc
// Specks of light that drift where the old magic is. INSTANCE_CUSTOM is a phase, how far it strays, its size and its hue.
varying vec4 glow;

void vertex() {
    vec4 k = INSTANCE_CUSTOM;
    vec3 at = MODEL_MATRIX[3].xyz;
    vec2 corner = VERTEX.xy - at.xy;
    float t = TIME * (.16 + .1 * fract(k.x * 7.)) + k.x * 80.;
    at += vec3(sin(t * 1.3), .55 * sin(t * .9 + 2.), cos(t)) * k.y;
    vec3 eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
    float away = length(eye - at);
    vec3 to = (eye - at) / away;
    vec3 side = normalize(cross(vec3(0., 1., 0.), to));
    // They come and go, and are lost against the day from far off.
    float shine = pow(.5 + .5 * sin(TIME * (.5 + fract(k.x * 13.)) + k.x * 60.), 3.) * smoothstep(34., 14., away);
    float size = k.z * (.6 + .4 * shine) * step(.01, shine);
    at += (side * corner.x + cross(to, side) * corner.y) * size;
    glow = vec4(mix(vec3(.25, .85, 1.), vec3(.75, .6, 1.), k.w), shine);
    VERTEX = at;
}

void fragment() {
    float r = length(UV - .5) * 2.;
    float f = exp(-r * r * 9.) + .22 * exp(-r * r * 2.6) * (1. - smoothstep(.7, 1., r));
    ALBEDO = (glow.rgb + exp(-r * r * 30.)) * f * glow.a * 1.5 * dim;
}
