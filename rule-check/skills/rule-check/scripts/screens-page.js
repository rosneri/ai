// Runs inside the browser page. Renders one combination of values and applies one look rule.
// window.__check is the bundled check file: { dimensions, mount(v, root), look?(v, root) }.
(function () {
  let unmount = null;
  const frame = () => new Promise((done) => requestAnimationFrame(() => done()));

  const seen = (el) => {
    const s = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    return s.visibility !== "hidden" && s.display !== "none" && r.width > 1 && r.height > 1;
  };
  const all = (root) => [root, ...document.body.querySelectorAll("*")].filter(seen);
  const ownText = (el) =>
    [...el.childNodes]
      .filter((n) => n.nodeType === 3)
      .map((n) => n.textContent)
      .join("")
      .trim();
  const name = (el) => {
    const text = (ownText(el) || el.textContent || "").trim().slice(0, 30);
    return `<${el.tagName.toLowerCase()}>${text ? ` "${text}"` : ""}`;
  };
  const scrolls = (el) => {
    for (let p = el.parentElement; p && p !== document.body; p = p.parentElement)
      if (/auto|scroll/.test(getComputedStyle(p).overflowX)) return true;
    return false;
  };

  // Any CSS colour to [r, g, b, a], through a canvas, so that oklch() and others work.
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 1;
  const pen = canvas.getContext("2d", { willReadFrequently: true });
  const rgba = (colour) => {
    pen.clearRect(0, 0, 1, 1);
    pen.fillStyle = colour;
    pen.fillRect(0, 0, 1, 1);
    const [r, g, b, a] = pen.getImageData(0, 0, 1, 1).data;
    return [r, g, b, a / 255];
  };
  const over = (top, under) => [0, 1, 2].map((i) => top[i] * top[3] + under[i] * (1 - top[3]));
  const light = (c) => {
    const [r, g, b] = c.map((v) => {
      const x = v / 255;
      return x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  /** The colour behind an element, or null when an image or a gradient makes it unknown. */
  const behind = (el) => {
    const layers = [];
    for (let e = el; e; e = e.parentElement) {
      const s = getComputedStyle(e);
      if (s.backgroundImage !== "none") return null;
      const c = rgba(s.backgroundColor);
      if (c[3] > 0) layers.unshift(c);
      if (c[3] === 1) break;
    }
    const page =
      matchMedia("(prefers-color-scheme: dark)").matches &&
      /dark/.test(getComputedStyle(document.documentElement).colorScheme)
        ? [18, 18, 18]
        : [255, 255, 255];
    return layers.reduce((under, top) => over(top, under), page);
  };

  const CONTROLS = "a[href], button, input:not([type=hidden]), select, textarea, [role=button]";
  const controls = (root) => all(root).filter((el) => el.matches(CONTROLS));
  const result = (applies, bad, expected, cause, say) => ({
    applies,
    holds: bad.length === 0,
    expected,
    did: bad.length ? say(bad) : "As expected.",
    cause,
    bad: bad.map((b) => b.el ?? b),
  });
  const listed = (bad) =>
    bad
      .slice(0, 3)
      .map((b) => (b.el ? `${name(b.el)} ${b.why}` : name(b)))
      .join("; ") + (bad.length > 3 ? ` and ${bad.length - 3} more` : "");

  const LOOKS = {
    renders(root, errors) {
      const bad = errors.length || !root.firstChild ? [root] : [];
      return result(true, bad, "The view renders with no error.", "does not render", () =>
        errors.length ? errors[0] : "It rendered nothing.",
      );
    },
    overflow(root) {
      const width = document.documentElement.clientWidth;
      const bad = all(root).filter((el) => {
        const r = el.getBoundingClientRect();
        return (r.right > width + 1 || r.left < -1) && !scrolls(el);
      });
      // The outermost element is enough.
      const top = bad.filter((el) => !bad.includes(el.parentElement));
      return result(
        true,
        top,
        "Nothing goes past the sides of the view.",
        "too wide",
        (b) => `Past the side: ${listed(b)}`,
      );
    },
    clipped(root) {
      const texts = all(root).filter((el) => el.textContent.trim());
      const bad = texts.filter((el) => {
        const s = getComputedStyle(el);
        const hidesX = /hidden|clip/.test(s.overflowX) && s.textOverflow !== "ellipsis";
        const hidesY = /hidden|clip/.test(s.overflowY);
        return (
          (hidesX && el.scrollWidth > el.clientWidth + 1) ||
          (hidesY && el.scrollHeight > el.clientHeight + 1)
        );
      });
      return result(
        texts.length > 0,
        bad,
        "No text is cut off.",
        "text is cut off",
        (b) => `Cut off: ${listed(b)}`,
      );
    },
    contrast(root) {
      let measured = 0;
      const bad = [];
      for (const el of all(root)) {
        if (!ownText(el) || el.closest(":disabled, [aria-disabled=true]")) continue;
        const back = behind(el);
        if (!back) continue;
        measured++;
        const s = getComputedStyle(el);
        const front = over(rgba(s.color), back);
        const [hi, lo] = [light(front), light(back)].sort((a, b) => b - a);
        const ratio = (hi + 0.05) / (lo + 0.05);
        const size = parseFloat(s.fontSize);
        const need = size >= 24 || (size >= 18.66 && Number(s.fontWeight) >= 700) ? 3 : 4.5;
        if (ratio < need) bad.push({ el, why: `has ${ratio.toFixed(2)}:1, needs ${need}:1` });
      }
      return result(measured > 0, bad, "Text has enough contrast.", "low contrast", listed);
    },
    "target-size"(root) {
      const found = controls(root).filter(
        (el) => !(el.tagName === "A" && getComputedStyle(el).display === "inline"),
      );
      const bad = found.flatMap((el) => {
        const r = el.getBoundingClientRect();
        return r.width < 24 || r.height < 24
          ? [{ el, why: `is ${Math.round(r.width)} by ${Math.round(r.height)} px` }]
          : [];
      });
      return result(
        found.length > 0,
        bad,
        "Each control is 24 by 24 px or more.",
        "small control",
        listed,
      );
    },
    names(root) {
      const found = controls(root);
      const bad = found.filter(
        (el) =>
          !(
            el.getAttribute("aria-label")?.trim() ||
            el.getAttribute("aria-labelledby") ||
            el.getAttribute("title")?.trim() ||
            el.textContent.trim() ||
            el.querySelector("img[alt]:not([alt=''])") ||
            el.labels?.length ||
            (el.matches("input[type=submit], input[type=button]") && el.value)
          ),
      );
      return result(
        found.length > 0,
        bad,
        "Each control has a name.",
        "control with no name",
        (b) => `No name: ${listed(b)}`,
      );
    },
    overlap(root) {
      const texts = all(root).filter((el) => ownText(el));
      const boxes = texts.map((el) => {
        const range = document.createRange();
        range.selectNodeContents(el);
        return [el, [...range.getClientRects()]];
      });
      const bad = [];
      boxes.forEach(([a, ra], i) => {
        for (const [b, rb] of boxes.slice(i + 1)) {
          if (a.contains(b) || b.contains(a)) continue;
          const hit = ra.some((x) =>
            rb.some(
              (y) =>
                Math.min(x.right, y.right) - Math.max(x.left, y.left) > 2 &&
                Math.min(x.bottom, y.bottom) - Math.max(x.top, y.top) > 2,
            ),
          );
          if (hit) bad.push({ el: a, why: `is on top of ${name(b)}` });
        }
      });
      return result(
        texts.length > 1,
        bad,
        "Texts are not on top of each other.",
        "texts overlap",
        listed,
      );
    },
  };

  window.__meta = () =>
    window.__check.dimensions.map((d) => ({
      key: d.key,
      label: d.label,
      plain: d.plain ?? 0,
      values: d.values.map((v) => ({
        label: v.label,
        why: v.why,
        value: ["string", "number", "boolean"].includes(typeof v.value) ? v.value : null,
      })),
    }));

  window.__show = async (indexes) => {
    try {
      unmount?.();
    } catch {
      // A broken view must not stop the next one.
    }
    unmount = null;
    document.body.innerHTML = "";
    const v = Object.fromEntries(
      window.__check.dimensions.map((d, i) => [d.key, d.values[indexes[i]].value]),
    );
    if (v.theme) {
      document.documentElement.dataset.theme = v.theme;
      document.documentElement.classList.toggle("dark", v.theme === "dark");
    }
    document.documentElement.style.fontSize = v.textScale ? `${v.textScale}%` : "";
    const root = document.createElement("div");
    root.id = "root";
    document.body.append(root);
    window.__v = v;
    try {
      const done = await window.__check.mount(v, root);
      if (typeof done === "function") unmount = done;
    } catch (error) {
      return String(error?.message ?? error);
    }
    await frame();
    await frame();
    await document.fonts.ready;
    return null;
  };

  window.__lookAt = async (look, errors) => {
    const root = document.getElementById("root");
    let found;
    if (errors.length && look !== "renders") found = LOOKS.renders(root, errors);
    else if (look === "custom") found = await window.__check.look(window.__v, root);
    else if (LOOKS[look]) found = LOOKS[look](root, errors);
    else throw new Error(`No look rule "${look}". Use ${Object.keys(LOOKS).join(", ")} or custom.`);
    window.__bad = found.bad ?? [];
    const { bad, ...rest } = found;
    return rest;
  };

  window.__mark = (on) => {
    for (const el of window.__bad ?? []) el.style.outline = on ? "2px dashed #e5484d" : "";
  };

  window.__height = () =>
    Math.max(
      ...[...document.body.querySelectorAll("*")].map((el) => el.getBoundingClientRect().bottom),
      40,
    );
})();
