shader_type canvas_item;
// The soft shadow on the page of what hangs over it: thick lines from one end to the other by way of the middle.
uniform vec2 a = vec2(0.);
uniform vec2 m = vec2(0.);
uniform vec2 b = vec2(0.);
uniform float wide = 20.;
uniform float soft = 40.;
uniform float much = .4;
uniform vec2 size = vec2(1200., 1600.);

float away(vec2 p, vec2 from, vec2 to) {
    vec2 d = to - from;
    return length(p - from - d * clamp(dot(p - from, d) / max(dot(d, d), 1.), 0., 1.));
}

void fragment() {
    vec2 p = UV * size;
    float d = min(away(p, a, m), away(p, m, b));
    COLOR = vec4(.10, .05, .02, much * smoothstep(wide + soft, wide - soft * .6, d));
}
