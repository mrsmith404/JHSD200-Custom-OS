"""Generate a crisp 1920x1080@30fps 'Gemini Smart TV' bootanimation.zip + previews."""
import math
import os
import shutil
import zipfile
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ASSETS = r".\work\custom_assets"
STAGE_BA = r".\work\rom_stage\system_add\media\bootanimation.zip"
TMP = os.path.join(ASSETS, "gemini_ba_tmp")
if os.path.exists(TMP):
    shutil.rmtree(TMP)
os.makedirs(os.path.join(TMP, "part0"), exist_ok=True)
os.makedirs(os.path.join(TMP, "part1"), exist_ok=True)

W, H = 1920, 1080
FONT_B = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 104)
FONT_R = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 104)
FONT_CRED = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 30)


def ease_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_in_out(t):
    t = max(0.0, min(1.0, t))
    return 0.5 * (1.0 - math.cos(math.pi * t))


def make_spark_mask(size, cx, cy, r_outer, angle_deg=0.0):
    """Draw a smooth anti-aliased 4-point Gemini star mask at 2x supersampling."""
    ss = 2
    mw, mh = size[0] * ss, size[1] * ss
    mask = Image.new("L", (mw, mh), 0)
    d = ImageDraw.Draw(mask)
    pts = []
    steps = 160
    rad0 = math.radians(angle_deg)
    ro = r_outer * ss
    # Gemini 4-point star curve: (|cos t|^p + |sin t|^p) exponent gives concave swooping sides
    for i in range(steps):
        th = 2.0 * math.pi * i / steps
        c = math.cos(th)
        s = math.sin(th)
        # Astroid-like concave 4-point star radius as function of angle
        # At 0, 90, 180, 270 -> r = ro; at 45 deg -> r = 0.22 * ro
        s2 = abs(math.sin(2.0 * th))
        r = ro * (1.0 - 0.78 * (s2 ** 0.72))
        x = r * c
        y = r * s
        rx = x * math.cos(rad0) - y * math.sin(rad0) + cx * ss
        ry = x * math.sin(rad0) + y * math.cos(rad0) + cy * ss
        pts.append((rx, ry))
    d.polygon(pts, fill=255)
    return mask.resize(size, Image.LANCZOS)


def make_gradient_patch(size, phase_deg):
    """Create a smooth Gemini blue -> violet -> coral -> cyan angular gradient."""
    # Render small 160x160 gradient then resize smoothly for speed
    gw, gh = 160, 160
    grad = Image.new("RGB", (gw, gh))
    px = grad.load()
    stops = [
        (66, 133, 244),   # Google/Gemini Blue
        (155, 114, 203),  # Gemini Violet
        (217, 101, 112),  # Gemini Coral/Rose
        (100, 181, 246),  # Soft Cyan-Blue
        (66, 133, 244),   # Wrap
    ]
    ph = math.radians(phase_deg)
    for y in range(gh):
        dy = (y - gh / 2.0) / (gh / 2.0)
        for x in range(gw):
            dx = (x - gw / 2.0) / (gw / 2.0)
            ang = (math.atan2(dy, dx) + ph) % (2.0 * math.pi)
            u = ang / (2.0 * math.pi) * 4.0
            idx = int(u) % 4
            frac = u - int(u)
            c0, c1 = stops[idx], stops[idx + 1]
            r = int(c0[0] + (c1[0] - c0[0]) * frac)
            g = int(c0[1] + (c1[1] - c0[1]) * frac)
            b = int(c0[2] + (c1[2] - c0[2]) * frac)
            px[x, y] = (r, g, b)
    return grad.resize(size, Image.BILINEAR)


# Precompute text width for layout centering
_tmp_d = ImageDraw.Draw(Image.new("RGB", (10, 10)))
W_GEM = _tmp_d.textlength("Gemini", font=FONT_B)
W_TV = _tmp_d.textlength(" Smart TV", font=FONT_R)
SPARK_FINAL_R = 72
GAP = 36
TOTAL_W = (SPARK_FINAL_R * 2) + GAP + W_GEM + W_TV
BASE_X = (W - TOTAL_W) / 2.0
FINAL_SPARK_CX = BASE_X + SPARK_FINAL_R
TEXT_X = BASE_X + (SPARK_FINAL_R * 2) + GAP
CY = H * 0.47


def render_frame(spark_cx, spark_cy, spark_r, spark_rot, grad_phase, glow_alpha, text_alpha, cred_alpha, shimmer_pos=None):
    frame = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    patch_sz = 360
    px0 = int(spark_cx - patch_sz // 2)
    py0 = int(spark_cy - patch_sz // 2)

    grad = make_gradient_patch((patch_sz, patch_sz), grad_phase).convert("RGBA")
    mask = make_spark_mask((patch_sz, patch_sz), patch_sz / 2.0, patch_sz / 2.0, spark_r, spark_rot)

    # Outer soft aura
    if glow_alpha > 0.01:
        aura_mask = mask.filter(ImageFilter.GaussianBlur(28))
        aura = Image.new("RGBA", (patch_sz, patch_sz), (0, 0, 0, 0))
        aura.paste(grad, (0, 0))
        aura_a = aura_mask.point(lambda p: int(p * 0.55 * glow_alpha))
        aura.putalpha(aura_a)
        frame.alpha_composite(aura, (px0, py0))

    # Crisp foreground spark
    spark = grad.copy()
    spark.putalpha(mask)
    frame.alpha_composite(spark, (px0, py0))

    # "Gemini Smart TV" text layer
    if text_alpha > 0.01:
        t_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        td = ImageDraw.Draw(t_layer)
        ty = int(CY - 62)
        a_main = int(255 * text_alpha)
        a_sub = int(225 * text_alpha)
        td.text((TEXT_X, ty), "Gemini", font=FONT_B, fill=(255, 255, 255, a_main))
        td.text((TEXT_X + W_GEM, ty), " Smart TV", font=FONT_R, fill=(196, 206, 224, a_sub))

        if shimmer_pos is not None:
            # Subtle soft brightness highlight sweeping across the text
            shim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            sd = ImageDraw.Draw(shim)
            sx = int(TEXT_X + shimmer_pos * (W_GEM + W_TV))
            sd.ellipse([sx - 120, ty - 30, sx + 120, ty + 150], fill=(140, 185, 255, 45))
            shim = shim.filter(ImageFilter.GaussianBlur(30))
            # Mask shimmer to text alpha
            s_a = ImageChops.multiply(shim.split()[3], t_layer.split()[3])
            shim.putalpha(s_a)
            t_layer = Image.alpha_composite(t_layer, shim)

        frame.alpha_composite(t_layer, (0, 0))

    # Subtle bottom credit
    if cred_alpha > 0.01:
        cd = ImageDraw.Draw(frame)
        cw = cd.textlength("github.com/mrsmith404", font=FONT_CRED)
        cd.text(((W - cw) / 2.0, H - 96), "github.com/mrsmith404", font=FONT_CRED, fill=(125, 134, 150, int(255 * cred_alpha)))

    return frame.convert("RGB")


print("Rendering part0 (45 frames)...")
for i in range(45):
    t = i / 44.0
    if t < 0.45:
        u = ease_out_cubic(t / 0.45)
        cx = W / 2.0
        r = 18.0 + (98.0 - 18.0) * u
        rot = -55.0 * (1.0 - u)
        glow = 0.25 + 0.75 * u
        ta = 0.0
        ca = 0.0
    else:
        u = ease_in_out((t - 0.45) / 0.55)
        cx = (W / 2.0) + (FINAL_SPARK_CX - W / 2.0) * u
        r = 98.0 + (SPARK_FINAL_R - 98.0) * u
        rot = 0.0
        glow = 1.0 - 0.25 * u
        ta = ease_out_cubic(max(0.0, (t - 0.58) / 0.42))
        ca = ease_out_cubic(max(0.0, (t - 0.70) / 0.30))
    im = render_frame(cx, CY, r, rot, i * 4.5, glow, ta, ca)
    im.save(os.path.join(TMP, "part0", f"{i:04d}.png"), optimize=True)
    if i == 18:
        im.save(os.path.join(ASSETS, "preview_gemini_intro.png"))
    if i == 44:
        im.save(os.path.join(ASSETS, "preview_gemini_settled.png"))

print("Rendering part1 (60 frames loop)...")
for i in range(60):
    th = 2.0 * math.pi * i / 60.0
    r = SPARK_FINAL_R * (1.0 + 0.055 * math.sin(th))
    glow = 0.72 + 0.28 * (0.5 + 0.5 * math.sin(th))
    grad_phase = 44 * 4.5 + i * 6.0  # 360 deg smooth loop!
    shimmer = (i / 59.0) * 1.4 - 0.2
    im = render_frame(FINAL_SPARK_CX, CY, r, 0.0, grad_phase, glow, 1.0, 1.0, shimmer_pos=shimmer)
    im.save(os.path.join(TMP, "part1", f"{i:04d}.png"), optimize=True)
    if i == 15:
        im.save(os.path.join(ASSETS, "preview_gemini_loop.png"))

desc_path = os.path.join(TMP, "desc.txt")
with open(desc_path, "w", encoding="ascii", newline="\n") as f:
    f.write("1920 1080 30\np 1 0 part0\np 0 0 part1\n")

out_zip = os.path.join(ASSETS, "bootanimation_gemini.zip")
with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_STORED) as z:
    z.write(desc_path, "desc.txt")
    for part in ("part0", "part1"):
        pdir = os.path.join(TMP, part)
        for fn in sorted(os.listdir(pdir)):
            z.write(os.path.join(pdir, fn), f"{part}/{fn}")

shutil.copy2(out_zip, STAGE_BA)
print(f"Built {out_zip}: {os.path.getsize(out_zip)/1048576:.2f} MiB")
