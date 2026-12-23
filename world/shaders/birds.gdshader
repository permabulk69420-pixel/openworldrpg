shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled, skip_vertex_transform;
// Jackdaws that wheel round the church tower. INSTANCE_CUSTOM is a phase, the size of the circle, how high, and how fast.
#include "light.gdshaderinc"
varying vec4 mist;

void vertex() {
    vec4 k = INSTANCE_CUSTOM;
    float t = TIME * .22 * (.8 + .4 * k.w) + k.x * 6.283;
    float wide = 9. + 22. * k.y;
    vec3 foot = MODEL_MATRIX[3].xyz;
    vec3 at = foot + vec3(cos(t) * wide + 5. * sin(t * .31 + k.x * 9.), 6. * k.z + 2.2 * sin(t * 1.7 + k.x * 20.), sin(t) * wide * .8);
    vec3 ahead = normalize(vec3(-sin(t) * wide, 2.2 * 1.7 * cos(t * 1.7 + k.x * 20.) * .5, cos(t) * wide * .8));
    vec3 out_ = normalize(cross(ahead, vec3(0., 1., 0.)));
    // They bank into the turn, flap in bursts and glide between.
    vec3 high = normalize(cross(out_, ahead) - out_ * .45);
    out_ = cross(ahead, high);
    float burst = smoothstep(-.2, .3, sin(TIME * .7 + k.x * 30.));
    float beat = sin(TIME * 17. + k.x * 50.) * mix(.12, .75, burst) + .12;
    vec3 v = VERTEX;
    v.y += abs(v.x) * beat;
    at += out_ * v.x + high * v.y + ahead * -v.z;
    vec3 eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
    mist = air(at, eye);
    VERTEX = (VIEW_MATRIX * vec4(at, 1.)).xyz;
    NORMAL = vec3(0., 0., 1.);
}

void fragment() {
    ALBEDO = seen(mix(vec3(.018, .019, .024), mist.rgb, mist.a));
}
