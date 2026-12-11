/* =========================================================
   꾸미기 캐릭터: 몸 + 볼터치 + 코 + 입 + 눈 + 헤어 를 겹쳐서 한 장으로
   부위 그림은 tools/build_parts.py 가 같은 머리 기준으로 맞춰둔 것
   ========================================================= */
const Avatar = (() => {
  const DIR = "../assets/characters/parts/";
  const pad = (n) => String(n).padStart(2, "0");
  const cache = {};
  let meta = null;

  const HAIR_COLORS = [
    { key: "choco", name: "초코", swatch: "#7b5139" },
    { key: "dark", name: "다크브라운", swatch: "#4f3326" },
    { key: "black", name: "흑발", swatch: "#2a2321" },
    { key: "milk", name: "밀크브라운", swatch: "#a97d5b" },
    { key: "ash", name: "애쉬", swatch: "#7d8189" },
    { key: "rose", name: "로즈브라운", swatch: "#9a686c" },
  ];

  function img(name) {
    if (!cache[name]) {
      cache[name] = new Promise((res, rej) => {
        const im = new Image();
        im.onload = () => res(im);
        im.onerror = rej;
        im.src = DIR + name + ".png";
      });
    }
    return cache[name];
  }

  function load() {
    if (meta) return Promise.resolve(meta);
    return fetch(DIR + "parts.json").then((r) => r.json()).then((m) => { meta = m; return m; });
  }

  const keysOf = (p) => ({
    body: `body-${pad(p.body)}`,
    blush: `blush-${pad(p.blush)}`,
    nose: `nose-${pad(p.nose)}`,
    mouth: `mouth-${pad(p.mouth)}`,
    eyes: `eyes-${pad(p.eyes)}`,
    hair: `hair-${pad(p.hair)}-${p.hairColor}`,
  });

  function blank(w, h) {
    const c = document.createElement("canvas");
    c.width = w; c.height = h;
    return c;
  }

  // look: 0 정면, 1 오른쪽을 보는 얼굴 (왼쪽은 그리는 쪽에서 좌우 뒤집기)
  async function compose(p, look = 0) {
    await load();
    const k = keysOf(p);
    const [body, blush, nose, mouth, eyes, hair] = await Promise.all(
      [k.body, k.blush, k.nose, k.mouth, k.eyes, k.hair].map(img));
    const [CW, CH] = meta.canvas;
    const c = blank(CW, CH);
    const g = c.getContext("2d");
    const shift = look ? meta.D * 0.075 : 0;
    g.drawImage(body, 0, 0);
    [blush, nose, mouth, eyes].forEach((im) => g.drawImage(im, shift, look ? 1 : 0));
    g.drawImage(hair, shift * 0.35, 0);
    // 발끝 아래 빈 곳은 잘라내서, 그림 맨 아래 = 발바닥
    const feet = meta.bodies[p.body].feet + 2;
    const out = blank(CW, feet);
    out.getContext("2d").drawImage(c, 0, 0);
    out.complete = true;
    out.naturalWidth = CW;
    out.naturalHeight = feet;
    return out;
  }

  // 부위 그림에서 그려진 부분만 잘라낸 미리보기
  async function thumb(name, pad_ = 6) {
    const im = await img(name);
    const c = blank(im.width, im.height);
    const g = c.getContext("2d");
    g.drawImage(im, 0, 0);
    const d = g.getImageData(0, 0, im.width, im.height).data;
    let x0 = im.width, y0 = im.height, x1 = 0, y1 = 0;
    for (let y = 0; y < im.height; y++) for (let x = 0; x < im.width; x++) {
      if (d[(y * im.width + x) * 4 + 3] > 20) {
        if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
      }
    }
    x0 = Math.max(0, x0 - pad_); y0 = Math.max(0, y0 - pad_);
    x1 = Math.min(im.width - 1, x1 + pad_); y1 = Math.min(im.height - 1, y1 + pad_);
    const out = blank(x1 - x0 + 1, y1 - y0 + 1);
    out.getContext("2d").drawImage(c, x0, y0, out.width, out.height, 0, 0, out.width, out.height);
    return out;
  }

  const rnd = (n) => Math.floor(Math.random() * n);
  function random() {
    return {
      body: rnd(meta.bodies.length),
      hair: rnd(meta.hair.length),
      hairColor: HAIR_COLORS[rnd(HAIR_COLORS.length)].key,
      eyes: rnd(meta.face.eyes),
      nose: rnd(meta.face.nose),
      mouth: rnd(meta.face.mouth),
      blush: rnd(meta.face.blush),
    };
  }

  function valid(p) {
    if (!p || !meta) return false;
    return p.body < meta.bodies.length && p.hair < meta.hair.length && p.eyes < meta.face.eyes &&
      p.nose < meta.face.nose && p.mouth < meta.face.mouth && p.blush < meta.face.blush &&
      HAIR_COLORS.some((c) => c.key === p.hairColor);
  }

  return { load, compose, thumb, random, valid, keysOf, HAIR_COLORS, get meta() { return meta; }, pad };
})();
