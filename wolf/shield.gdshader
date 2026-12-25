shader_type spatial;

varying vec3 local;
void vertex(){
    local = VERTEX;
}
float hash(vec2 uv) {
    vec3 p = fract(uv.xyx * .1031);
    p += dot(p, p.zyx + 31.32);
    return fract((p.x + p.y) * p.z);
}
void fragment(){
    vec2 p = local.xy;
    float r = length(p);
    float grain = hash(floor(p*1500.));
    vec3 c = COLOR.rgb;
    if (UV.x > .5){
        float board = p.x * 13. + .5;
        float line = abs(fract(board) - .5);
        float streak = sin(730.*p.x + 2.6*sin(p.y*18. + 3.*sin(board)));
        float fiber = hash(floor(vec2(p.x*530., p.y*8.)+streak*.3));
        if (local.z < 0.) {
            float ray = cos(8.*atan(p.y,p.x));
            float dye = step(.6, ray + ( .211-r ) * 8.);
            c = mix(vec3(.41,.081,.044), vec3(.85,.62,.31), dye);
        }
        c *= (.79 + .3*fiber + .077*streak + .24*hash(vec2(floor(board)))) * (1.-.7*smoothstep(.472,.5,line));
        METALLIC = 0.;
        ROUGHNESS = .81;
    } else {
        c *= .89+.24*grain;
        METALLIC = .46;
        ROUGHNESS = .41;
    }
    ALBEDO = c * (.86 + .25*grain);
}
