
struct Cam { vp: mat4x4f, inv: mat4x4f, light: mat4x4f, eye: vec4f, right: vec4f, up: vec4f,
             sun: vec4f, env: vec4f, off: vec4f, fire: vec4f, earth: vec4f };  // env: czas, kosmos 0..1, wysokosc m, pora dnia
struct Obj { model: mat4x4f, color: vec4f };
@group(0) @binding(0) var<uniform> cam: Cam;
@group(0) @binding(1) var<storage, read> objs: array<Obj>;

fn hash(p: vec3f) -> f32 {
  var q = fract(p * 0.3183099 + vec3f(0.1, 0.2, 0.3));
  q *= 17.0;
  return fract(q.x * q.y * q.z * (q.x + q.y + q.z));
}
@group(1) @binding(2) var field: texture_3d<f32>;
@group(1) @binding(3) var field_sampler: sampler;

fn noise(p: vec3f) -> f32 {
  let f = fract(p);
  return textureSampleLevel(field, field_sampler, (floor(p) + f*f*(3.0-2.0*f) + .5)/64.0, 0.0).r;
}
fn turbulence(p0: vec3f) -> f32 {
  var p = p0;
  var a = .5;
  var value = 0.;
  for (var i = 0; i < 7; i++) {
    value += a * noise(p);
    p = vec3f(.8*p.y-.6*p.z, .6*p.y+.8*p.z, p.x) * 2.07 + vec3f(2.4,8.2,3.8);
    a *= .5;
  }
  return value;
}
fn fbm(p0: vec3f) -> f32 {
  var p = p0; var a = 0.5; var s = 0.0;
  for (var i = 0; i < 5; i++) { s += a * noise(p); p = p * 2.03 + vec3f(1.7, 9.2, 3.1); a *= 0.5; }
  return s;
}
// Przekrój krateru z asymetrycznym światłem i ciemną ścianą wewnętrzną.
fn crater(p: vec3f, light: vec3f) -> f32 {
  let i = floor(p);
  let center = vec3f(hash(i),hash(i+17.),hash(i+31.))*.28+.36;
  let radius = .11+.235*hash(i+53.);
  let delta = (fract(p)-center)/radius;
  let q = length(delta);
  let l = dot(delta,light);
  let bank = exp(-65.*(q-.94)*(q-.94));
  let bowl = 1.-smoothstep(.46,1.,q);
  return bank*(.24+.52*l)-bowl*(.26+.85*l);
}
fn lin(c: vec3f) -> vec3f { return pow(c, vec3f(2.2)); }
// Dwie warstwy z paralaksą i cieniem od strony przeciwnej do światła.
fn clouds(d: vec3f, maxd: f32) -> vec4f {
  let layer = 1180. - cam.env.z - cam.eye.y;
  let dist = layer / d.y;
  if (abs(d.y) < .008 || dist <= 0. || dist > maxd || cam.env.y > .9) { return vec4f(0.); }
  let q = (cam.eye.xz + cam.off.xz + d.xz*dist + vec2f(cam.env.x * 6., 0.))*.00145;
  let light = max(dot(d,cam.sun.xyz),0.);
  let opacity = exp(-dist/26500.) * smoothstep(.008,.060,abs(d.y)) * (1.-cam.env.y);
  let p = vec3f(q.x, 3.8 + cam.env.x*.008, q.y);
  let wind = fbm(p*.85+3.);
  let a = p + vec3f(wind, 0., -wind) * 1.15;
  let body = turbulence(a);
  var density = smoothstep(.506,.682, body);
  let sun = cam.sun.xyz;
  var lit = 1.-smoothstep(.42,.68,body);
  var high = 0.;
  if (cam.off.w > .5) {
    let edge = fbm(a+sun*.21);
    lit = clamp(.4 + (body-edge)*3.1 + (0.57-body)*1.6,0.,1.);
    let wisps = vec3f(q * vec2f(.7,3.2) + wind*.82, 6.1);
    high = smoothstep(.47,.69,turbulence(wisps))*.29;
    if (cam.off.w > 1.5) {
      let side = turbulence(a + d*.18 + vec3f(0., .14, 0.));
      density = max(density, smoothstep(.524,.72,side)*.84);
      lit = clamp(lit + (side-edge)*.8, 0.,1.);
    }
  }
  let shadowCol = tod3(vec3f(.30,.46,.74), vec3f(.16,.095,.15), vec3f(.008,.016,.045));
  let lightCol = tod3(vec3f(1.7,1.82,1.95),vec3f(1.8,.63,.24),vec3f(.052,.09,.16));
  let silver = pow(light, 12.) * (1.-density) * 1.55;
  var color = mix(shadowCol,lightCol,lit*lit + silver);
  color = mix(lightCol * .68, color, smoothstep(0.,.26,density));
  return vec4f(color,clamp((density + high*(1.-density)) * opacity,0.,1.));
}
// pora dnia: 0 dzien, 1 zloty wieczor, 2 noc
fn tod3(day: vec3f, gold: vec3f, night: vec3f) -> vec3f {
  if (cam.env.w > 1.5) { return night; }
  if (cam.env.w > 0.5) { return gold; }
  return day;
}
fn night() -> f32 { return step(1.5, cam.env.w); }
fn horizon() -> vec3f {
  return mix(tod3(vec3f(.69,.81,.94),vec3f(.89,.55,.37),vec3f(.13,.20,.31)),vec3f(.006,.009,.023),cam.env.y);
}
fn sky_color(d: vec3f) -> vec3f {
  let h = max(0.,d.y);
  let zenith = tod3(vec3f(.054,.245,.57),vec3f(.027,.095,.25),vec3f(.007,.017,.068));
  let middle = tod3(vec3f(.27,.53,.83),vec3f(.32,.33,.53),vec3f(.042,.083,.18));
  let low = mix(horizon(), middle, 1.-exp(-h * 6.5));
  let col = mix(low,zenith,smoothstep(.04,.77,h));
  let sd = max(dot(d,cam.sun.xyz),0.);
  let glow = tod3(vec3f(.3,.37,.45),vec3f(1.2,.39,.083),vec3f(.015,.031,.071));
  let haze = glow * (pow(sd, 7.)*.88*exp(-h*4.) + pow(sd, 55.)*.4);
  return mix(lin(col)+haze, vec3f(.00028,.00062,.00195),cam.env.y);
}
@group(1) @binding(0) var smap: texture_depth_2d;
@group(1) @binding(1) var ssam: sampler_comparison;

struct V { @builtin(position) pos: vec4f, @location(0) n: vec3f, @location(1) wp: vec3f,
           @location(2) lp: vec3f, @location(3) col: vec4f, @location(4) localSun: vec3f };

fn world_vertex(p: vec3f, n: vec3f, i: u32) -> V {
  let o = objs[i];
  let w = o.model * vec4f(p, 1.0);
  let m = mat3x3f(o.model[0].xyz, o.model[1].xyz, o.model[2].xyz);
  let s = vec3f(dot(m[0], m[0]), dot(m[1], m[1]), dot(m[2], m[2]));
  var v: V;
  v.pos = cam.vp * w; v.wp = w.xyz; v.lp = p; v.col = o.color;
  v.localSun = transpose(m) * cam.sun.xyz;
  v.n = m * (n / max(s, vec3f(1e-6)));
  return v;
}
// kolysanie lisci i trawy na wietrze (material 15, siatki w ukladzie ziemi)
fn sway(p: vec3f, i: u32) -> vec3f {
  if (i32(objs[i].color.a + 0.5) != 15) { return p; }
  let t = cam.env.x;
  let amp = min(p.y, 9.0) * 0.028;
  let gust = 0.6 + 0.4 * sin(t * 0.37 + p.x * 0.02);
  return p + vec3f(sin(t * 1.7 + p.x * 0.31 + p.z * 0.17), 0.25 * sin(t * 2.6 + p.x), cos(t * 1.3 + p.z * 0.29)) * amp * gust;
}
@vertex fn vs(@location(0) p: vec3f, @location(1) n: vec3f, @builtin(instance_index) i: u32) -> V {
  return world_vertex(sway(p, i), n, i);
}
@vertex fn vs_shadow(@location(0) p: vec3f, @builtin(instance_index) i: u32) -> @builtin(position) vec4f {
  return cam.light * objs[i].model * vec4f(sway(p, i), 1.0);
}

fn shadow(wp: vec3f, n: vec3f) -> f32 {
  if (cam.off.w < .5) {return 1.;}
  let texel = max(.01, cam.sun.w);
  let q = cam.light * vec4f(wp + n * texel * 1.5, 1.0);
  let uv = q.xy * vec2f(0.5, -0.5) + 0.5;
  let inside = min(min(uv.x,uv.y),min(1.-uv.x,1.-uv.y));
  if (inside <= 0. || q.z>=1. || q.z<=0.) {return 1.;}
  var s = 0.0;
  for (var x = -1; x <= 1; x++) {
    for (var y = -1; y <= 1; y++) {
      s += textureSampleCompareLevel(smap, ssam, uv + vec2f(f32(x), f32(y)) * 1.18 / vec2f(textureDimensions(smap)), q.z - .00005);
    }
  }
  return mix(1.,s/9.,smoothstep(0.,.065,inside));
}

fn belts(p: vec3f, count: f32) -> f32 {
  let phase = p.y * count + fbm(p*8.)*2.7 + fbm(p*32.)*.79;
  return .5+.26*sin(phase)+.15*sin(phase*2.36)+.09*cos(phase*5.);
}
fn planet(v: V, n: vec3f, view: vec3f, mat: i32) -> vec4f {
  let p = normalize(v.lp);
  let light = normalize(v.localSun);
  let sun = cam.sun.xyz;
  let lit = dot(n,sun);
  var day = max(lit,0.);
  var col = v.col.rgb;
  var air = col;
  if (mat>=38) {
    let r = length(v.lp);
    let shadowed = dot(p,light)<0. && length(cross(v.lp,light))<1.;
    let shadowGain = select(.86,.08,shadowed);
    let grain = noise(vec3f(r*175.,8.,.5));
    let b = noise(vec3f(r*25.,.3,1.));
    let gap = abs(r-1.94)<.042 || abs(r-2.14)<.009;
    if (gap || (mat==39 && (r<1.53 || r>1.91 || b<.55))) {discard;}
    let shade = (.45+.34*b+.21*grain)*select(select(.40,1.,r>1.45),.59,r>1.94);
    return vec4f(vec3f(1.,.817,.62)*shade*shade*shadowGain*select(1.,.32,mat==39),1.);
  }
  let detail = turbulence(p*13.);
  if (mat==30) {
    let cr = crater(p*6.,light)+crater(p*17.,light)+.58*crater(p*55.,light)+.31*crater(p*156.,light);
    col *= (.7+.6*detail)*max(.3,1.+.8*cr);
    air = vec3f(.02);
  } else if (mat==31) {
    let sulfur = turbulence(p*vec3f(3.,7.,3.) + fbm(p*5.)*1.35);
    col = mix(vec3f(.57,.30,.103),vec3f(1.,.896,.61),smoothstep(.26,.69,sulfur))*(.84+.27*detail);
  } else if (mat==33) {
    let low = turbulence(p*4.5+detail*.66);
    col = mix(vec3f(.26,.127,.066),vec3f(.98,.55,.285),smoothstep(.3,.72,low))*(.66+.6*detail);
    col *= 1.+.34*crater(p*8.,light)+.28*crater(p*34.,light);
    col = mix(col, vec3f(.92,.9,.87),smoothstep(.951,.99,abs(p.y)+.08*(detail-.45)));
  } else if (mat==34) {
    let dx = vec2f(atan2(p.x,p.z)-.37,p.y+.276)*vec2f(4.4,8.85);
    let dist = length(dx);
    let storm = exp(-dist*dist*.52);
    var flow = p;
    flow.y += .14*storm*sin(atan2(dx.y,dx.x)+dist*2.);
    let b = belts(flow,38.) + .2*(detail-.5);
    col = mix(vec3f(.48,.226,.12),vec3f(.99,.88,.71),smoothstep(.14,.83,b));
    col = mix(col,vec3f(.84,.34,.18)*(.95+.22*sin(dist*13.+detail*4.)),1.-smoothstep(.47,1.05,dist));
  } else if (mat==35) {
    col = mix(vec3f(.75,.55,.36),vec3f(1.,.91,.73),belts(p,39.)) * (1.-.19*abs(p.y));
    let t = -p.y/light.y;
    let r = length(p+t*light);
    if (t>0. && r>1.18 && r<2.24 && abs(r-1.94)>.043) {day *= .24;}
  } else if (mat==36) {
    col = mix(vec3f(.24,.69,.79),vec3f(.67,.93,.91),.28*belts(p,47.)+.69*abs(p.y));
  } else {
    col = mix(vec3f(.07,.18,.55),vec3f(.24,.54,.93),belts(p,28.)*.66+.19);
    col += vec3f(.69,.85,.92)*smoothstep(.61,.79,detail)*smoothstep(.5,.8,belts(p,16.));
  }
  let rim = pow(1.-clamp(dot(n,view),0.,1.),3.);
  let c = lin(max(col,vec3f(.0)))*(.008+1.79*day) + air*rim*.53*smoothstep(-.23,.57,lit);
  return vec4f(c,1.);
}

@fragment fn fs(v: V) -> @location(0) vec4f {
  let mat = i32(v.col.a + 0.5);
  var base = v.col.rgb;
  var rough = 0.55; var metal = 0.0; var emit = vec3f(0.0);
  var n = normalize(v.n);
  let view = normalize(cam.eye.xyz - v.wp);
  if (dot(n, view) < 0.0) { n = -n; }
  let sun = cam.sun.xyz;
  if (mat >= 30) {return planet(v,n,view,mat);}
  let ang = atan2(v.lp.z, v.lp.x);

  if (mat == 4) {          // pomaranczowa pianka izolacyjna
    let g = fbm(v.lp * 1.3);
    base *= 0.72 + 0.55 * g + 0.10 * noise(v.lp * 7.0);
    base *= 1.0 - 0.25 * step(0.95, fract(v.lp.y / 5.5));
    rough = 0.85;
  }
  if (mat == 5) {          // biale panele z liniami i nitami
    let line = max(step(0.975, fract(v.lp.y / 3.4)), step(0.97, fract(ang * 1.9099)));
    base *= (0.93 + 0.12 * noise(v.lp * 2.0)) * (1.0 - 0.28 * line);
    base *= 1.0 - 0.22 * smoothstep(9.0, 0.0, v.lp.y) * fbm(v.lp * vec3f(2.0, 0.3, 2.0));
    rough = 0.35;
  }
  if (mat == 6) {          // metal
    base *= 0.85 + 0.25 * noise(v.lp * vec3f(14.0, 1.0, 14.0)) - 0.12 * step(0.8, fract(v.lp.y * 5.0));
    rough = 0.28; metal = 0.8;
  }
  if (mat == 7) {          // poszycie kapsuly z folii
    let c = floor(vec2f(ang * 6.0, v.lp.y * 3.0));
    base *= 0.8 + 0.4 * hash(vec3f(c, 1.0));
    rough = 0.22; metal = 0.7;
  }
  if (mat == 3) {          // panele sloneczne
    let uv = vec2f(v.lp.x,v.lp.z)+.5;
    let grid = abs(fract(uv*vec2f(8.,6.))-.5);
    let wire = smoothstep(.447,.496,max(grid.x,grid.y));
    let border = step(.483,max(abs(v.lp.x),abs(v.lp.z)));
    let glint = pow(1.-clamp(dot(view,n),0.,1.),2.);
    let tint = vec3f(.052,.15,.39) + vec3f(.24,.17,.35)*glint + .052*hash(vec3f(floor(uv*vec2f(8.,6.)),0.));
    base = mix(tint,vec3f(.68,.77,.88),max(wire*.61,border));
    rough = .27; metal = .32;
  }
  if (mat == 8) {          // beton
    base *= 0.82 + 0.3 * fbm(v.wp * 0.18) - 0.06 * step(0.96, fract((v.wp.x + cam.off.x) / 9.0));
    rough = 0.95;
  }
  if (mat == 9) { base *= 0.85 + 0.3 * noise(v.wp * 0.9); rough = 0.5; metal = 0.25; }
  if (mat == 11) {         // czasza spadochronu w pasy
    base = mix(vec3f(0.95), vec3f(0.95, 0.30, 0.05), step(0.5, fract(ang * 1.2732)));
    rough = 0.8;
  }
  if (mat == 2) {          // mapa: ocean, plaza, trawa, bagna, drogi
    let q = v.wp.xz + cam.off.xz;
    let big = fbm(vec3f(q * 0.006, 0.0));
    let coast = q.x - 330.0 - 150.0 * (fbm(vec3f(q.y * 0.004, 2.0, 0.0)) - 0.5) - 25.0 * big;
    base = mix(vec3f(0.10, 0.22, 0.07), vec3f(0.30, 0.38, 0.13), fbm(vec3f(q * 0.035, 3.0)));
    base = mix(base, vec3f(0.42, 0.36, 0.20), smoothstep(0.55, 0.68, fbm(vec3f(q * 0.011, 7.0))) * 0.7);
    base *= 0.85 + 0.3 * noise(vec3f(q * 0.9, 0.0));
    let detail = 1.0 - smoothstep(30.0, 180.0, length(cam.eye.xyz - v.wp));
    base *= 1.0 + detail * (0.35 * (noise(vec3f(q * 6.0, 2.0)) - 0.5) + 0.25 * (noise(vec3f(q * 19.0, 5.0)) - 0.5));
    base = mix(base, vec3f(0.45, 0.33, 0.20), smoothstep(0.62, 0.78, fbm(vec3f(q * 0.08, 21.0))) * 0.55);
    let lagoon = smoothstep(0.63, 0.66, fbm(vec3f(q * 0.0035, 11.0))) * smoothstep(170.0, 260.0, length(q));
    let crawler = (1.0 - smoothstep(9.0, 11.0, abs(q.x + 6.0))) * step(25.0, q.y);
    let road = (1.0 - smoothstep(3.0, 4.0, abs(q.y - 70.0 - 18.0 * sin(q.x * 0.012)))) * step(q.x, 300.0);
    let ring = 1.0 - smoothstep(2.5, 3.5, abs(length(q) - 82.0));
    base = mix(base, vec3f(0.36, 0.34, 0.30) * (0.8 + 0.4 * noise(vec3f(q * 0.7, 1.0))), max(crawler * (1.0 - step(2.0, abs(abs(q.x + 6.0) - 4.0)) * 0.0), ring));
    base = mix(base, vec3f(0.14, 0.14, 0.15) * (0.85 + 0.3 * noise(vec3f(q * 8.0, 3.0))), road);
    let dash = road * (1.0 - step(0.14, abs(q.y - 70.0 - 18.0 * sin(q.x * 0.012)))) * step(0.5, fract(q.x * 0.11));
    base = mix(base, vec3f(0.95, 0.75, 0.10), dash);
    base = mix(base, vec3f(0.55, 0.53, 0.46), 1.0 - smoothstep(52.0, 56.0, length(q)));
    if (crawler>.02) {
      let lane = abs(q.x+6.);
      let paint = max(1.-smoothstep(.058,.12,abs(lane-8.3)), (1.-smoothstep(.08,.14,lane))*step(.54,fract(q.y*.112)));
      let gravel = noise(vec3f(q*24.,8.));
      let curb = smoothstep(8.7,9.,lane);
      let wear = .95 + .19*gravel - .085*smoothstep(.6,.9,cos(lane*3.1));
      let crossing = step(abs(q.y-341.),2.)*step(.52,fract(q.x*.74))*(1.-curb);
      base = mix(base,mix(vec3f(.23,.248,.278)*wear+curb*.1,vec3f(.87,.86,.75),max(crossing,paint)),crawler);
    }
    var water = max(lagoon * (1.0 - max(crawler, road)), smoothstep(-2.0, 2.0, coast));
    let beach = (1.0 - smoothstep(12.0, 24.0, abs(coast + 8.0))) * (1.0 - water);
    base = mix(base, vec3f(0.80, 0.70, 0.48) * (0.9 + 0.2 * noise(vec3f(q * 2.0, 0.0))), beach);
    rough = 1.0;
    if (water > 0.01) {
      let t = cam.env.x;
      let wave = dot(q,vec2f(.37,.91));
      let a = fbm(vec3f(q * vec2f(.45,.82) + vec2f(t * .41, 0.),t * .33)) + .075*sin(wave*2.1+t*1.9);
      let b = fbm(vec3f(q * vec2f(.84,1.5) - vec2f(.0,t*.73),t*.23))+.09*sin(wave*.92-t*1.7);
      let fade = 1.0 / (1.0 + length(cam.eye.xyz - v.wp) * 0.002);
      let wn = normalize(vec3f((a - 0.5) * 0.7 * fade, 1.0, (b - 0.5) * 0.7 * fade));
      var deep = mix(vec3f(0.02, 0.22, 0.30), vec3f(0.01, 0.07, 0.19), smoothstep(0.0, 160.0, coast));
      let foam = (1.0 - smoothstep(0.0, 9.0, abs(coast - 4.0 - 3.0 * sin(t * 1.3 + q.y * 0.05)))) * step(0.45, noise(vec3f(q * 0.5, t)));
      deep = mix(deep, vec3f(0.85), foam);
      base = mix(base, deep, water);
      n = normalize(mix(n, wn, water));
      rough = mix(1.0, 0.12, water);
      let fr = pow(1.0 - max(dot(n, view), 0.0), 5.0);
      let refl = reflect(-view,n);
      let glitter = pow(max(dot(refl,sun),0.),290.);
      emit = (sky_color(vec3f(refl.x,abs(refl.y),refl.z)) * (.04+.61*fr) + vec3f(1.,.77,.5)*glitter*2.)*water;
    }
  }
  if (mat == 1) {
    // Odrębne współrzędne powierzchni i wirującego pasa chmur
    let p = normalize(v.lp);
    let humid = turbulence(p*12.3 + 4.);
    let height = turbulence(p*5.7 + .75 * fbm(p*8.) + humid*.28);
    let coast = smoothstep(.506,.522,height);
    var land = mix(vec3f(.39,.32,.187),vec3f(.085,.213,.134),smoothstep(.30,.63,humid));
    let mountains = 1.-abs(turbulence(p*83.+humid)-.54)*3.;
    land *= (.52+mountains*.72);
    land = mix(land,vec3f(.75,.82,.91),smoothstep(.72,.86,height+abs(p.y)*.055));
    let shallows = smoothstep(.465,.517,height);
    base = mix(mix(vec3f(.018,.102,.261),vec3f(.03,.38,.48),shallows),land,coast);
    let route = p*16. + vec3f(cam.env.x*.008,0.,0.);
    let weather = turbulence(route*.68 + 7.3);
    let f = route + vec3f(weather,humid,p.y)*2.1;
    let fieldA = turbulence(f*vec3f(1.0,1.9,1.0)+fbm(f*2.7));
    let fine = turbulence(f*8.6+fieldA*1.6);
    let cloudsA = smoothstep(.43,.69,fieldA*.74+fine*.26+.32*(weather-.5));
    let ice = smoothstep(.91,.994,abs(p.y)+humid*.061);
    let cloud = max(ice,cloudsA);
    base *= .98-.28*smoothstep(.48,.62,fieldA);
    base = mix(base,vec3f(.86,.917,1.)*(.60+.68*fine),cloud);
    let cities = pow(max(0.,noise(p*570.)-.56)*2.27,3.) * smoothstep(.53,.69,humid);
    emit = vec3f(1.9,.8,.24)*cities*coast*(1.-cloud)*(1.-smoothstep(-.19,.06,dot(n,sun)));
    rough = mix(.30,.98,max(coast,cloud));
  }
  if (mat == 12) {
    let p = normalize(v.lp);
    let lunarLight = normalize(v.localSun);
    let regolith = turbulence(p * 73.);
    let plains = smoothstep(.43,.60,turbulence(p * 4.6+regolith*.26));
    let relief = crater(p*8.2, lunarLight)+.86*crater(p*21.1+4.,lunarLight)
         + .54*crater(p*57.5+9.,lunarLight) + .32*crater(p*149.,lunarLight);
    base = vec3f(.5,.501,.514) * (.63+.78*regolith)*(.95-.38*plains)
         * clamp(1.+relief*.72,.32,1.45) * (.87+.26*noise(p*420.));
    rough = 1.;
  }
  if (mat == 13) { rough = 0.4; }
  if (mat == 14) {         // okna: za dnia szklo, w nocy swiatlo w srodku
    let lit = night() * step(0.3, hash(floor(v.wp * 0.35)));
    emit = vec3f(2.6, 1.7, 0.7) * lit;
    base = vec3f(0.06, 0.12, 0.22); rough = 0.1; metal = 0.6;
  }
  if (mat == 15) {   // liscie i trawa
    base *= 0.70 + 0.65 * noise(v.lp * 1.9) + 0.15 * noise(v.lp * 9.0);
    rough = 0.75;
  }
  if (mat == 16) {   // lakier samochodowy
    base *= 0.97 + 0.06 * noise(v.lp * 90.0);
    rough = 0.16; metal = 0.25;
  }
  if (mat == 17) { base *= 0.8 + 0.35 * noise(v.lp * 40.0); rough = 0.85; }   // guma
  if (mat == 18) {   // tkanina skafandra: splot i zagniecenia
    let weave = noise(v.lp * 55.0);
    let fold = noise(v.lp * vec3f(9.0, 16.0, 9.0));
    base *= 0.90 + 0.10 * weave + 0.16 * fold;
    rough = 0.9;
  }
  if (mat == 19) { base *= 0.92 + 0.14 * noise(v.lp * 14.0); rough = 0.6; }   // skora
  let albedo = lin(max(base,vec3f(0.)));
  if (mat == 13) { emit = albedo * mix(select(.18,2.4,cam.env.w>.5), 6.2, night()); }
  let l = max(dot(n, sun), 0.0);
  var sh = 1.0;
  if (mat != 1 && mat != 12) { sh = shadow(v.wp, n); }
  let h = normalize(sun + view);
  let power = exp2(10.0 * (1.0 - rough) + 1.0);
  let f0 = mix(vec3f(0.04), albedo, metal);
  let spec = f0 * pow(max(dot(n, h), 0.0), power) * (power + 8.0) / 25.0;
  let sunc = tod3(vec3f(2.6, 2.4, 2.1), vec3f(3.3, 1.85, 0.95), vec3f(0.20, 0.28, 0.50));
  let sky = mix(tod3(vec3f(0.35, 0.50, 0.75), vec3f(0.42, 0.36, 0.52), vec3f(0.035, 0.052, 0.115)), vec3f(0.05, 0.07, 0.12), cam.env.y);
  let bounce = mix(tod3(vec3f(0.16, 0.14, 0.09), vec3f(0.20, 0.11, 0.06), vec3f(0.012, 0.016, 0.030)), vec3f(0.08, 0.16, 0.30), cam.env.y);
  let amb = mix(bounce, sky, n.y * 0.5 + 0.5);
  var c = albedo * (1.0 - metal * 0.6) * (amb + sunc * l * sh * 0.75) + spec * sunc * l * sh + emit;
  let rim = pow(1.0 - max(dot(n, view), 0.0), 4.0);
  c += f0 * sky * rim * metal * 2.0;
  if (mat != 1 && mat != 2) { c += sky * rim * 0.12; }
  if (mat == 15) {   // swiatlo przeswitujace przez liscie
    c += albedo * sunc * pow(max(dot(view, -sun), 0.0), 3.0) * 0.6 * sh + albedo * sunc * 0.10;
  }
  if (mat == 16 || mat == 7 || mat == 14 || mat == 6) {   // odbicie nieba w lakierze i szybach
    let refl = reflect(-view, n);
    let earth = vec3f(.035,.13,.34) * smoothstep(.15,.55,-refl.y);
    let env = mix(mix(bounce*.62,sky_color(refl),smoothstep(-.09,.12,refl.y)),earth,cam.env.y);
    let fr = select(.05,.29,mat==7 || mat==14) + .68 * pow(1.-clamp(dot(n,view),0.,1.),4.);
    c = mix(c, env, fr * select(0.55, 0.85, mat == 7)) + sunc * pow(max(dot(refl, sun), 0.0), 470.0) * 1.32 * sh;
  }
  if (mat == 18) { c += albedo * sky * rim * 0.9; }
  if (mat == 19) { c += albedo * vec3f(0.25, 0.06, 0.03) * rim * sunc; }
  if (mat != 1 && mat != 12) {
    if (cam.env.w > .5 && cam.env.z < 1200.) {      // reflektory wyrzutni
      for (var k = 0; k < 4; k++) {
        let corner = vec2f(f32(k & 1) * 2.0 - 1.0, f32(k >> 1) * 2.0 - 1.0) * 52.0;
        let lp = vec3f(corner.x - cam.off.x, -7.0 - cam.env.z, corner.y - cam.off.z);
        let to = lp - v.wp;
        let dd = dot(to, to);
        let dir = to * inverseSqrt(max(dd, 0.01));
        let spot = smoothstep(.67,.97,dot(-dir,normalize(vec3f(-corner.x,48.,-corner.y))));
        let pool = 1./(1.+dd*.02);
        c += albedo * vec3f(1.10,1.01,.92) * max(dot(n,dir),.0) * (spot*1.55/(1.+dd/8500.) + pool*2.1) * mix(.105,.69,night());
      }
    }
    if (cam.fire.w > 0.0) {                          // blask silnikow
      let to = cam.fire.xyz - v.wp;
      let dd = dot(to, to);
      c += albedo * vec3f(1.0, 0.52, 0.18) * cam.fire.w * max(dot(n, to * inverseSqrt(max(dd, 0.01))), 0.12) / (1.0 + dd / 700.0);
    }
  }

  if (mat == 12) {
    c = albedo * (vec3f(.012,.019,.036) + 2.15 * l);
  } else if (mat == 1) {
    let edge = 1. - clamp(dot(n,view),0.,1.);
    let sunlit = smoothstep(-.15,.42,dot(n,sun));
    c = c*mix(.02,1.,sunlit) + emit*(1.-sunlit);
    c += (vec3f(.008,.047,.155)*(.32+2.*edge*edge) + vec3f(.13,.41,.81)*pow(edge,5.)) * (.12+sunlit);
    c += vec3f(.25,.58,1.) * pow(edge,14.) * (.12+sunlit);
  } else {
    let d = length(v.wp - cam.eye.xyz);
    let sunfog = pow(max(0.,dot(-view,sun)),6.);
    let haze = lin(horizon()) + tod3(vec3f(.25),vec3f(.67,.27,.078),vec3f(.025)) * sunfog;
    c = mix(c, haze, (1. - exp(-max(d-108.,0.) / (2600. + cam.env.z * 4.))) * (1.-cam.env.y));
    let cl = clouds((v.wp - cam.eye.xyz) / d, d);
    c = mix(c, cl.rgb, cl.a);
  }
  return vec4f(c, 1.0);
}

// ---- pioropusz ognia
@fragment fn fs_plume(v: V) -> @location(0) vec4f {
  let k = clamp(-v.lp.y, 0.0, 1.0);
  let srb = i32(v.col.a + 0.5) == 20;
  let t = cam.env.x;
  let turb = fbm(vec3f(v.lp.x * 2.5, v.lp.y * 9.0 + t * 22.0, v.lp.z * 2.5));
  let facing = abs(dot(normalize(v.n), normalize(cam.eye.xyz - v.wp)));
  var a = pow(1.0 - k, 1.6) * smoothstep(0.0, 0.86, facing) * (0.35 + 1.3 * turb);
  var c = mix(vec3f(1.5, 0.78, 0.26), v.col.rgb, smoothstep(0.0, 0.35, k));
  c = mix(c, vec3f(0.8, 0.12, 0.02), smoothstep(0.25, .92, k));
  var gain = 2.55;
  if (!srb) {   // dysze wodorowe: blekit z "diamentami Macha"
    let diamonds = pow(max(sin(k * 42.0), 0.0), 6.0) * (1.0 - cam.env.y) * (1.0 - k);
    c = mix(vec3f(0.75, 0.85, 1.0), v.col.rgb, smoothstep(0.0, 0.3, k)) + vec3f(1.5, 0.9, 0.7) * diamonds;
    gain = 1.8;
  }
  return vec4f(c * gain, clamp(a, 0.0, 1.0));
}

// ---- niebo: gradient, slonce, chmury, gwiazdy
struct S { @builtin(position) pos: vec4f, @location(0) ndc: vec2f };
@vertex fn vs_sky(@builtin(vertex_index) i: u32) -> S {
  var q = array<vec2f, 3>(vec2f(-1,-1), vec2f(3,-1), vec2f(-1,3));
  var o: S; o.pos = vec4f(q[i], 0.9999999, 1.0); o.ndc = q[i]; return o;
}
@fragment fn fs_sky(s: S) -> @location(0) vec4f {
  let far = cam.inv * vec4f(s.ndc, .5, 1.);
  let d = normalize(far.xyz / far.w - cam.eye.xyz);
  let space = cam.env.y;
  let sun = cam.sun.xyz;
  let sd = clamp(dot(d,sun),0.,1.);
  var c = sky_color(d);
  let starry = max(space, night() * .76 * smoothstep(.01,.35,d.y));
  if (starry > .0) {
    let band = dot(d,normalize(vec3f(.62,.85,-.35)));
    let dust = turbulence(d*5.2);
    let nebula = exp(-17.*band*band) * smoothstep(.28,.78, dust);
    c += starry * (.14+nebula) * vec3f(.011,.018,.048) * smoothstep(.22,.74,turbulence(d*18.+dust*3.));
    for (var i=0; i<2; i++) {
      let g = d * (130.+f32(i)*228.);
      let cell = floor(g);
      let r = hash(cell);
      if (r > .985 - nebula*.022) {
        let v = fract(g) - .5;
        let tint = mix(vec3f(.51,.68,1.),vec3f(1.,.79,.55),hash(cell+4.));
        let intensity = pow(hash(cell+17.),4.);
        let star = exp(-dot(v,v)*mix(65.,24.,f32(i)));
        c += tint * starry * star * (.13 + 3.3*intensity)/(1.+f32(i)*2.);
      }
    }
  }
  if (night() > .5) {
    let disk = 1.-smoothstep(.018,.019,length(d-sun));
    c += vec3f(.80,.89,1.) * (disk*(.8+1.4*fbm(d*220.)) + pow(sd,510.)*.17);
  } else {
    let solar = mix(tod3(vec3f(1.,.92,.78),vec3f(1.,.64,.26),vec3f(1.)),vec3f(1.),space);
    let disk = 1.-smoothstep(.012,.014,length(d-sun));
    c += solar * (disk*38. + pow(sd,1450.)*2.4 + pow(sd,150.)*.46);
  }
  if (cam.earth.w > 0.) {
    let to = cam.earth.xyz - cam.eye.xyz;
    let height = length(cross(d,to))/cam.earth.w - 1.;
    if (dot(d,to)>0. && height<.15) {
      let radial = normalize(dot(d,to)*d - to);
      let day = smoothstep(-.25,.25,dot(radial,sun));
      let h = max(height,0.);
      c += (vec3f(.048,.26,.88)*exp(-h*134.) + vec3f(.35,.68,1.)*exp(-h*560.))*(.08+day);
    }
  }
  let cl = clouds(d,1e9);
  return vec4f(mix(c,cl.rgb,cl.a),1.);
}
// ---- czasteczki (dym i iskry)
struct P { @builtin(position) pos: vec4f, @location(0) uv: vec2f, @location(1) col: vec4f, @location(2) seed: f32 };
@vertex fn vs_p(@builtin(vertex_index) i: u32, @builtin(instance_index) ii: u32,
                @location(0) c: vec4f, @location(1) col: vec4f) -> P {
  var q = array<vec2f, 6>(vec2f(-1,-1), vec2f(1,-1), vec2f(1,1), vec2f(-1,-1), vec2f(1,1), vec2f(-1,1));
  let w = c.xyz + (cam.right.xyz * q[i].x + cam.up.xyz * q[i].y) * c.w;
  var o: P; o.pos = cam.vp * vec4f(w, 1.0); o.uv = q[i]; o.col = col; o.seed = dot(col.rgb,vec3f(3.,7.,13.)) + c.w*.16; return o;
}
@fragment fn fs_glow(p: P) -> @location(0) vec4f {
  let a = max(0.0, 1.0 - dot(p.uv, p.uv));
  return vec4f(p.col.rgb, p.col.a * a * a);
}
@fragment fn fs_smoke(p: P) -> @location(0) vec4f {
  let n = fbm(vec3f(p.uv * 2.2, p.seed + cam.env.x*.22));
  let r = length(p.uv) + (n - 0.5) * 0.9;
  let a = 1.-smoothstep(.22,1.,r);
  let light = 0.55 + 0.45 * clamp(dot(p.uv, vec2f(dot(cam.sun.xyz, cam.right.xyz), dot(cam.sun.xyz, cam.up.xyz))) + 0.3 + n * 0.5, 0.0, 1.0);
  let tint = tod3(vec3f(1.0), vec3f(1.15, 0.80, 0.60), vec3f(0.14, 0.15, 0.20));
  return vec4f(lin(p.col.rgb) * (light * 1.3 * tint + vec3f(1.0, 0.45, 0.12) * min(cam.fire.w, 3.0) * night() * 0.35), p.col.a * a);
}
