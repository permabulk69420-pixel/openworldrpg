shader_type spatial;
render_mode unshaded, fog_disabled;
// Black iron, rubbed bright where hands have been.
#include "light.gdshaderinc"
uniform vec3 shade = vec3(1., 1., 0.); // sun, sky and lamps
varying vec3 at;
varying vec3 up;
varying float rubbed;
varying flat vec3 from;

void vertex() {
    at = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
    up = mat3(MODEL_MATRIX) * NORMAL;
    from = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
    rubbed = smoothstep(.02, -.07, VERTEX.y);
}

void fragment() {
    vec3 n = normalize(up);
    vec3 eye = normalize(from - at);
    float worn = rubbed * (.7 + .3 * sin(at.x * 310.) * sin(at.z * 270. + at.y * 190.));
    vec3 c = mix(vec3(.030, .028, .027), vec3(.12, .112, .104), worn) * (lit(n, shade.x, shade.y, 0.) + by_lamps(n, shade.z) + by_torch(n, at));
    float shine = pow(max(0., dot(n, normalize(eye + sun_way))), mix(18., 60., worn));
    c += sun_light * shade.x * shine * mix(.05, .35, worn);
    vec3 r = reflect(-eye, n);
    c += mix(ground_light, sky_light, smoothstep(-.4, .7, r.y)) * shade.y * mix(.05, .22, worn);
    ALBEDO = seen(c);
}
