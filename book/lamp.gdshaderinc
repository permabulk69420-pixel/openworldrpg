// The light over the open book. It has its own, whatever the hour or the place: a warm lamp up on the left, a weaker one on
// the right, and a little cold sky from everywhere.
uniform mat3 book_turn = mat3(1.); // which way the book is turned

vec3 lamp(vec3 colour, vec3 n, vec3 eye, float hollow, float shine, mat3 turn) {
    vec3 key = turn * vec3(-.47, .58, .66);
    vec3 fill = turn * vec3(.66, .38, .65);
    vec3 up = turn * vec3(0., 1., 0.);
    vec3 c = vec3(1.55, 1.34, 1.02) * max(0., dot(n, key) * .92 + .08) + vec3(.40, .36, .30) * max(0., dot(n, fill));
    c += mix(vec3(.13, .10, .08), vec3(.24, .27, .34), dot(n, up) * .5 + .5) * hollow;
    c *= colour;
    float tight = mix(12., 110., shine);
    c += vec3(1.3, 1.15, .9) * (pow(max(0., dot(n, normalize(eye + key))), tight) + .35 * pow(max(0., dot(n, normalize(eye + fill))), tight)) * shine * .55;
    return c + vec3(.24, .27, .34) * (.02 + .3 * shine) * pow(1. - max(0., dot(n, eye)), 4.);
}
