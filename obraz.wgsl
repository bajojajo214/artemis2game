
@group(0) @binding(0) var src: texture_2d<f32>;
@group(0) @binding(1) var sam: sampler;
@group(0) @binding(2) var b1: texture_2d<f32>;
@group(0) @binding(3) var b2: texture_2d<f32>;
@group(0) @binding(4) var b3: texture_2d<f32>;
@group(0) @binding(5) var b4: texture_2d<f32>;
@group(0) @binding(6) var hud: texture_2d<f32>;
struct Fx { sun: vec4f, cfg: vec4f, haze: vec4f };  // sun: uv, sila, czas; cfg: jakosc, pora, kosmos, proporcje
@group(0) @binding(7) var<uniform> fx: Fx;
fn rnd(p: vec2f) -> f32 { return fract(sin(dot(p, vec2f(12.9898, 78.233))) * 43758.5453); }

struct S { @builtin(position) pos: vec4f, @location(0) uv: vec2f };
@vertex fn vs(@builtin(vertex_index) i: u32) -> S {
  var q = array<vec2f, 3>(vec2f(-1,-1), vec2f(3,-1), vec2f(-1,3));
  var o: S; o.pos = vec4f(q[i], 0.0, 1.0); o.uv = q[i] * vec2f(0.5, -0.5) + 0.5; return o;
}
fn blur(t: texture_2d<f32>, uv: vec2f) -> vec3f {
  let px = 1.0 / vec2f(textureDimensions(t));
  var c = textureSampleLevel(t, sam, uv, 0.0).rgb * 4.0;
  for (var i = 0; i < 4; i++) {
    let o = vec2f(f32(i & 1) * 2.0 - 1.0, f32(i >> 1) * 2.0 - 1.0);
    c += textureSampleLevel(t, sam, uv + o * px * 1.2, 0.0).rgb;
  }
  return c / 8.0;
}
@fragment fn fs_bright(s: S) -> @location(0) vec4f {
  let c = blur(src, s.uv);
  let l = max(c.r, max(c.g, c.b));
  return vec4f(min(c * max(l - 1.2, 0.0) / max(l, 0.001), vec3f(8.0)), 1.0);
}
@fragment fn fs_down(s: S) -> @location(0) vec4f { return vec4f(blur(src, s.uv), 1.0); }
@fragment fn fs_final(s: S) -> @location(0) vec4f {
  var uv = s.uv;
  let t = fx.sun.w;
  let q = s.uv - 0.5;
  let fancy = step(0.5, fx.cfg.x);
  // drganie goracego powietrza przy dyszach
  let hd = (s.uv - fx.haze.xy) * vec2f(fx.cfg.w, 1.0);
  let heat = fx.haze.w * fancy * (1.-smoothstep(.0, max(.0001, fx.haze.z),length(hd)));
  uv += vec2f(sin(s.uv.y * 140.0 - t * 23.0), cos(s.uv.x * 110.0 + t * 19.0)) * heat * 0.004;
  var c = textureSampleLevel(src, sam, uv, 0.0).rgb;
  if (fx.cfg.x > 1.5) {   // lekka aberracja chromatyczna i wyostrzenie
    let ab = q * dot(q, q) * .00065 * (1. - fx.cfg.z);
    c.r = textureSampleLevel(src, sam, uv + ab, 0.0).r;
    c.b = textureSampleLevel(src, sam, uv - ab, 0.0).b;
    let px = 1.0 / vec2f(textureDimensions(src));
    let around = (textureSampleLevel(src, sam, uv + vec2f(px.x, 0.0), 0.0).rgb + textureSampleLevel(src, sam, uv - vec2f(px.x, 0.0), 0.0).rgb
                + textureSampleLevel(src, sam, uv + vec2f(0.0, px.y), 0.0).rgb + textureSampleLevel(src, sam, uv - vec2f(0.0, px.y), 0.0).rgb) * 0.25;
    c = max(c + clamp(c - around, vec3f(-0.15), vec3f(0.15)) * 0.19, vec3f(0.0));
  }
  if (fancy > 0.5 && fx.sun.z > 0.0) {
    // promienie swiatla od slonca
    var p = s.uv; var ray = vec3f(0.0); var w = 1.0;
    let step_uv = (fx.sun.xy - s.uv) / 32.0;
    let jitter = rnd(s.uv + fract(t));
    p += step_uv * jitter;
    for (var i = 0; i < 32; i++) {
      p += step_uv;
      let near = 1.-smoothstep(.0, .45, length((p - fx.sun.xy) * vec2f(fx.cfg.w, 1.0)));
      ray += textureSampleLevel(b2, sam, p, 0.0).rgb * w * near;
      w *= 0.94;
    }
    c += ray * 0.019 * fx.sun.z;
    // odblaski obiektywu, tylko gdy slonce nie jest zasloniete
    let open = clamp(dot(textureSampleLevel(b3, sam, fx.sun.xy, 0.0).rgb, vec3f(0.33)) * 1.5, 0.0, 1.0) * fx.sun.z;
    let axis = vec2f(0.5) - fx.sun.xy;
    for (var i = 1; i < 6; i++) {
      let gp = fx.sun.xy + axis * (f32(i) * 0.42);
      let d = length((s.uv - gp) * vec2f(fx.cfg.w, 1.0));
      let size = 0.02 + 0.018 * f32((i * 3) % 4);
      let tint = 0.5 + 0.5 * cos(vec3f(0.0, 2.1, 4.2) + f32(i) * 1.7);
      c += tint * (1. - smoothstep(size * .55, size, d)) * .025 * open;
    }
    let sd = (s.uv - fx.sun.xy) * vec2f(fx.cfg.w, 1.0);
    c += vec3f(0.5, 0.65, 1.0) * exp(-abs(sd.y) * 260.0) * exp(-abs(sd.x) * 3.5) * 0.35 * open;
  }
  let bloom = blur(b1, s.uv)*.20 + blur(b2, s.uv)*.16 + blur(b3, s.uv)*.125 + blur(b4, s.uv)*.095;
  c += bloom*(.83+.17*fancy);
  // Kompresja świateł z zachowaniem koloru płomieni
  let evening = fx.cfg.y > .5 && fx.cfg.y < 1.5;
  let exposure = mix(select(.93,.85,evening),1.04,fx.cfg.z);
  c = max(c,vec3f(0.)) * exposure;
  let peak = max(c.r,max(c.g,c.b));
  let aces = (c * (2.51*c + .03))/(c * (2.43*c + .59) + .14);
  let shoulder = c / (peak+.22);
  c = mix(aces,shoulder,.18*smoothstep(.55,3.8,peak));
  c = pow(clamp(c, vec3f(0.), vec3f(1.)),vec3f(1./2.2));
  let l = dot(c,vec3f(.2126,.7152,.0722));
  let hue = mix(vec3f(.91,1.00,1.07),vec3f(1.02,1.,.985),smoothstep(.095,.78,l));
  c = mix(vec3f(l),c,1.035)*mix(hue,vec3f(1.),fx.cfg.z*.66);
  c *= 1. - .32 * smoothstep(.055,.64,dot(q,q));
  c += (rnd(s.pos.xy)-.5) * .005;
  let overlay = textureSampleLevel(hud,sam,s.uv,0.);
  c = mix(c,overlay.rgb,overlay.a);
  return vec4f(c, 1.0);
}
