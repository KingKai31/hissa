// Aurora Silk live WebGL hero background — three3d.app (MIT)
// Installed through the three3d MCP (preset aurora-silk); ribbon colours moved to our accent family.
import { useEffect, useRef } from 'react';

const HERO_VERT = "\nattribute vec2 aPos;\nvoid main(){ gl_Position = vec4(aPos, 0.0, 1.0); }\n";
const HERO_FRAG = "\nprecision highp float;\nuniform vec2 uRes;\nuniform float uTime;\nuniform vec2 uMouse;\nuniform float uFrom;\nuniform float uTo;\nuniform float uMix;\n\nfloat hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }\nfloat noise(vec2 p){\n  vec2 i = floor(p); vec2 f = fract(p);\n  vec2 u = f * f * (3.0 - 2.0 * f);\n  return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x),\n             mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);\n}\nfloat fbm(vec2 p){\n  float v = 0.0; float a = 0.5;\n  mat2 m = mat2(1.6, 1.2, -1.2, 1.6);\n  for (int i = 0; i < 5; i++){ v += a * noise(p); p = m * p; a *= 0.5; }\n  return v;\n}\nmat2 rot(float a){ float c = cos(a); float s = sin(a); return mat2(c, -s, s, c); }\n\n/* 0 - Liquid Glass */\nvec3 liquid(vec2 p, vec2 m, float t){\n  p *= 1.25;\n  vec2 q = vec2(fbm(p + t * 0.07), fbm(p + vec2(5.2, 1.3) - t * 0.05));\n  vec2 w = p + 2.6 * q + m * 0.45;\n  float f = fbm(w + vec2(1.7, 9.2) + t * 0.04);\n  float e = 0.035;\n  float fx = fbm(w + vec2(1.7 + e, 9.2) + t * 0.04) - f;\n  float fy = fbm(w + vec2(1.7, 9.2 + e) + t * 0.04) - f;\n  vec3 n = normalize(vec3(-fx, -fy, e * 0.55));\n  vec3 l = normalize(vec3(m * 1.1 + vec2(0.35, 0.55), 0.85));\n  float diff = max(dot(n, l), 0.0);\n  float spec = pow(max(dot(reflect(-l, n), vec3(0.0, 0.0, 1.0)), 0.0), 28.0);\n  float fres = pow(1.0 - n.z, 2.0);\n  float k = f * 1.4 + q.x * 0.6;\n  vec3 ember = vec3(1.0, 0.42, 0.12);\n  vec3 glacier = vec3(0.35, 0.78, 0.86);\n  vec3 bone = vec3(0.95, 0.93, 0.89);\n  vec3 base = mix(vec3(0.035, 0.04, 0.045), ember * 0.85, smoothstep(0.45, 0.95, k));\n  base = mix(base, glacier * 0.75, smoothstep(0.55, 1.0, q.y * 1.3) * 0.75);\n  vec3 col = base * (0.35 + 0.75 * diff);\n  col += fres * mix(glacier, ember, 0.5 + 0.5 * sin(k * 6.0 + t * 0.3)) * 0.35;\n  col += spec * bone * 1.1;\n  return col;\n}\n\n/* 1 - Aurora Silk */\nvec3 aurora(vec2 p, vec2 m, float t){\n  vec3 col = mix(vec3(0.015, 0.018, 0.03), vec3(0.03, 0.045, 0.085), smoothstep(-0.6, 0.6, p.y));\n  for (int i = 0; i < 5; i++){\n    float fi = float(i);\n    float y = p.y - 0.1 + 0.12 * fi - m.y * 0.12;\n    y += 0.22 * sin(p.x * 1.2 + t * 0.22 + fi * 1.9 + m.x * 0.8);\n    y += 0.14 * (fbm(vec2(p.x * 1.6 + t * 0.08, fi * 3.1)) - 0.5);\n    float band = exp(-abs(y) * (7.0 + fi * 2.5));\n    float silk = 0.55 + 0.45 * sin(p.x * 22.0 + fbm(p * 2.4 + fi) * 7.0 + t * 0.5);\n    vec3 c = mix(vec3(0.20, 0.42, 0.86), vec3(0.55, 0.60, 0.72), smoothstep(0.0, 4.0, fi));\n    c = mix(c, vec3(0.55, 0.8, 1.0), 0.25 * sin(fi + t * 0.2) + 0.1);\n    col += c * band * silk * 0.30;\n  }\n  vec2 sp = floor(p * 160.0);\n  float star = pow(hash(sp), 80.0) * (0.6 + 0.4 * sin(t * 2.0 + hash(sp + 3.0) * 6.28));\n  col += vec3(0.9, 0.95, 1.0) * star * smoothstep(-0.2, 0.4, p.y) * 0.9;\n  return col;\n}\n\n/* 2 - Kinetic Prism Grid */\nfloat sdTri(vec2 p, float r){\n  const float k = 1.7320508;\n  p.x = abs(p.x) - r; p.y = p.y + r / k;\n  if (p.x + k * p.y > 0.0) p = vec2(p.x - k * p.y, -k * p.x - p.y) / 2.0;\n  p.x -= clamp(p.x, -2.0 * r, 0.0);\n  return -length(p) * sign(p.y);\n}\nvec3 prism(vec2 p, vec2 m, float t){\n  vec3 col = vec3(0.016, 0.018, 0.022);\n  float hz = -0.08 + m.y * 0.04;\n  col += vec3(1.0, 0.45, 0.15) * exp(-abs(p.y - hz) * 9.0) * 0.28;\n  if (p.y < hz){\n    float d = hz - p.y;\n    vec2 g = vec2((p.x - m.x * 0.25) / d, 1.0 / d + t * 0.8);\n    vec2 f = abs(fract(g * 0.55) - 0.5);\n    float w = 0.02 + d * 0.06;\n    float line = max(smoothstep(0.5 - w, 0.5, f.x), smoothstep(0.5 - w * 1.4, 0.5, f.y));\n    float fade = smoothstep(0.0, 0.55, d);\n    col += vec3(1.0, 0.48, 0.18) * line * fade * 0.75;\n    col += vec3(0.25, 0.7, 0.85) * line * fade * smoothstep(0.3, 0.9, d) * 0.25;\n  }\n  vec2 c = p - vec2(m.x * 0.08, 0.2 + m.y * 0.05);\n  float a = t * 0.35 + m.x * 0.8;\n  float r = 0.24 + 0.015 * sin(t);\n  float dR = sdTri(rot(a) * (c + vec2(0.006, 0.0)), r);\n  float dG = sdTri(rot(a) * c, r);\n  float dB = sdTri(rot(a) * (c - vec2(0.006, 0.0)), r);\n  col += vec3(exp(-abs(dR) * 140.0), exp(-abs(dG) * 140.0), exp(-abs(dB) * 140.0)) * 1.1;\n  float inside = smoothstep(0.003, -0.003, dG);\n  vec2 rc = rot(a) * c;\n  float caustic = 0.5 + 0.5 * sin(rc.x * 26.0 + rc.y * 14.0 + t * 1.5);\n  col = mix(col, col * 0.55 + vec3(0.08, 0.1, 0.12) + vec3(1.0, 0.6, 0.3) * caustic * 0.12, inside);\n  col += vec3(1.0, 0.55, 0.25) * exp(-max(dG, 0.0) * 14.0) * 0.12;\n  return col;\n}\n\n/* 3 - Orbital Particle Field */\nvec3 orbit(vec2 p, vec2 m, float t){\n  vec3 col = vec3(0.01, 0.012, 0.018);\n  p -= m * 0.07;\n  p = rot(0.18 + m.x * 0.12) * p;\n  float tilt = 0.36 + m.y * 0.08;\n  col += vec3(1.0, 0.55, 0.25) * 0.012 / (dot(p, p) + 0.012);\n  for (int i = 0; i < 4; i++){\n    float rr = 0.25 + float(i) * 0.17;\n    float ring = abs(length(p / vec2(1.6, tilt)) - rr);\n    col += vec3(0.5, 0.6, 0.7) * exp(-ring * 260.0) * 0.08;\n  }\n  for (int i = 0; i < 72; i++){\n    float fi = float(i);\n    float ri = floor(hash(vec2(fi, 1.3)) * 4.0);\n    float r = 0.25 + ri * 0.17 + (hash(vec2(fi, 9.1)) - 0.5) * 0.03;\n    float a = fi * 2.39996 + t * (0.32 / (r + 0.15));\n    vec2 c = vec2(cos(a) * r * 1.6, sin(a) * r * tilt);\n    float front = 0.5 + 0.5 * sin(a);\n    vec2 dv = p - c;\n    float d2 = dot(dv, dv);\n    vec3 pc = mix(vec3(0.6, 0.82, 1.0), vec3(1.0, 0.56, 0.22), step(0.62, hash(vec2(fi, 7.0))));\n    col += pc * (0.000035 + 0.00006 * front) / (d2 + 0.00004);\n  }\n  return col;\n}\n\nvec3 sceneCol(float id, vec2 p, vec2 m, float t){\n  if (id < 0.5) return liquid(p, m, t);\n  if (id < 1.5) return aurora(p, m, t) * 1.55;\n  if (id < 2.5) return prism(p, m, t) * 1.35;\n  return orbit(p, m, t) * 1.5;\n}\n\nvoid main(){\n  vec2 uv = gl_FragCoord.xy / uRes;\n  vec2 p = (gl_FragCoord.xy - 0.5 * uRes) / uRes.y;\n  vec3 col = sceneCol(uTo, p, uMouse, uTime);\n  if (uMix < 0.999) col = mix(sceneCol(uFrom, p, uMouse, uTime), col, uMix);\n  float v = smoothstep(1.35, 0.2, length((uv - 0.5) * vec2(uRes.x / uRes.y, 1.0)));\n  col *= mix(0.5, 1.0, v);\n  col = col / (1.0 + col * 0.35);\n  col += (hash(gl_FragCoord.xy + fract(uTime)) - 0.5) * 0.014;\n  gl_FragColor = vec4(max(col, 0.0), 1.0);\n}\n";
const HERO_PRESET = 1;

export default function Hero3DBackground({ className }: { className?: string }) {
  const ref = useRef<HTMLCanvasElement | null>(null);
  useEffect(() => {
    const canvas = ref.current;
    return canvas ? mountHero(canvas) : undefined;
  }, []);
  return (
    <canvas
      ref={ref}
      aria-hidden="true"
      className={className}
      style={{
        position: 'absolute',
        inset: 0,
        width: '100%',
        height: '100%',
        zIndex: 0,
        pointerEvents: 'none',
        display: 'block',
        background: '#0a0b0c',
      }}
    />
  );
}

function mountHero(canvas: HTMLCanvasElement) {
  const gl = canvas.getContext('webgl', {
    antialias: false,
    alpha: false,
    powerPreference: 'high-performance',
  });
  if (!gl) return () => {};
  const compile = (type: number, src: string) => {
    const sh = gl.createShader(type);
    if (!sh) throw new Error('three3d: shader allocation failed');
    gl.shaderSource(sh, src);
    gl.compileShader(sh);
    return sh;
  };
  const prog = gl.createProgram();
  if (!prog) return () => {};
  gl.attachShader(prog, compile(gl.VERTEX_SHADER, HERO_VERT));
  gl.attachShader(prog, compile(gl.FRAGMENT_SHADER, HERO_FRAG));
  gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return () => {};
  gl.useProgram(prog);

  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(
    gl.ARRAY_BUFFER,
    new Float32Array([-1, -1, 3, -1, -1, 3]),
    gl.STATIC_DRAW
  );
  const loc = gl.getAttribLocation(prog, 'aPos');
  gl.enableVertexAttribArray(loc);
  gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);

  gl.uniform1f(gl.getUniformLocation(prog, 'uFrom'), HERO_PRESET);
  gl.uniform1f(gl.getUniformLocation(prog, 'uTo'), HERO_PRESET);
  gl.uniform1f(gl.getUniformLocation(prog, 'uMix'), 1);
  const uRes = gl.getUniformLocation(prog, 'uRes');
  const uTime = gl.getUniformLocation(prog, 'uTime');
  const uMouse = gl.getUniformLocation(prog, 'uMouse');

  const mouse = { x: 0, y: 0, tx: 0, ty: 0 };
  const t0 = performance.now();
  const resize = () => {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const r = canvas.getBoundingClientRect();
    canvas.width = Math.max(1, Math.round(r.width * dpr));
    canvas.height = Math.max(1, Math.round(r.height * dpr));
    gl.viewport(0, 0, canvas.width, canvas.height);
  };
  const draw = (now: number) => {
    mouse.x += (mouse.tx - mouse.x) * 0.06;
    mouse.y += (mouse.ty - mouse.y) * 0.06;
    gl.uniform2f(uRes, canvas.width, canvas.height);
    gl.uniform1f(uTime, (now - t0) / 1000);
    gl.uniform2f(uMouse, mouse.x, mouse.y);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  };

  let raf = 0;
  let visible = true;
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const loop = (now: number) => {
    draw(now);
    raf = requestAnimationFrame(loop);
  };
  const sync = () => {
    cancelAnimationFrame(raf);
    raf = 0;
    if (visible && !document.hidden && !reduced) raf = requestAnimationFrame(loop);
  };
  const onMove = (e: PointerEvent) => {
    const r = canvas.getBoundingClientRect();
    mouse.tx = (e.clientX - r.left) / Math.max(r.width, 1) - 0.5;
    mouse.ty = 0.5 - (e.clientY - r.top) / Math.max(r.height, 1);
  };

  const io = new IntersectionObserver(([entry]) => {
    visible = Boolean(entry && entry.isIntersecting);
    sync();
  });
  io.observe(canvas);
  const ro = new ResizeObserver(() => {
    resize();
    draw(performance.now());
  });
  ro.observe(canvas);
  document.addEventListener('visibilitychange', sync);
  window.addEventListener('pointermove', onMove, { passive: true });
  resize();
  draw(t0 + 1200); // one still frame for reduced motion / first paint
  sync();

  return () => {
    cancelAnimationFrame(raf);
    io.disconnect();
    ro.disconnect();
    document.removeEventListener('visibilitychange', sync);
    window.removeEventListener('pointermove', onMove);
  };
}
