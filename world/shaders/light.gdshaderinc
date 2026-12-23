// The one place that says how things are lit. The sun and sky reaching each point are baked
// through the trees by tools/build.py. Colours and direction are globals, so they can change.
global uniform vec3 sun_way;
global uniform vec3 sun_light;
global uniform vec3 sky_light;
global uniform vec3 side_light;
global uniform vec3 ground_light;
global uniform vec4 haze; // colour, and how thick it is per metre

// `sun` and `sky` are how much of each gets here, `thin` how much sun shines through from behind.
vec3 lit(vec3 n, float sun, float sky, float thin) {
    // The eye opens up in the shade.
    sky = pow(sky, .55);
    float d = dot(n, sun_way);
    vec3 around = n.y > 0. ? mix(side_light, sky_light, n.y) : mix(side_light, ground_light, -n.y);
    // The sky is brighter on the sun's side, which gives things shape in the shade.
    around *= .80 + .42 * d;
    // Sunlight that has bounced about under the trees.
    around = around * sky + ground_light * (.16 + .4 * sun) * (1. - .5 * n.y);
    return sun_light * sun * (max(d, 0.) + thin * max(-d, 0.)) + around;
}

// Air between here and the eye, brighter towards the sun and thinner higher up.
vec4 air(vec3 at, vec3 eye) {
    vec3 to = at - eye;
    float far = length(to);
    float high = max(0., (at.y + eye.y) * .5);
    float thick = 1. - exp(-far * haze.a * exp(-high * .0022));
    float glow = pow(max(0., dot(to / max(far, .01), sun_way)), 6.);
    return vec4(haze.rgb * (1. + 1.1 * glow), thick);
}

// Bright light rolls off instead of clipping.
vec3 seen(vec3 c) {
    c *= 1.12;
    return c * (1. + c * .16) / (1. + c * .62);
}
