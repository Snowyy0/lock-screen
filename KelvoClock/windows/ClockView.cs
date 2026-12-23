using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;

namespace Kelvo
{
    /// <summary>Embedded layer images, decoded once per target width and shared between views.</summary>
    static class Art
    {
        public const double Half = 1040;          // canvas half-size in dial units (1000 = minute-track radius)
        public const int Steps = 36;              // light directions rendered per hand
        static readonly Dictionary<string, BitmapSource> cache = new Dictionary<string, BitmapSource>();

        public static Stream Open(string name) { return Assembly.GetExecutingAssembly().GetManifestResourceStream(name); }

        public static BitmapSource Get(string face, string layer, int width, Color? tint)
        {
            string key = face + "/" + layer + "@" + width + (tint.HasValue ? tint.Value.ToString() : "");
            lock (cache) { BitmapSource hit; if (cache.TryGetValue(key, out hit)) return hit; }
            BitmapSource b;
            using (Stream s = Open(face + "/" + layer + ".png"))
            {
                var img = new BitmapImage();
                img.BeginInit(); img.CacheOption = BitmapCacheOption.OnLoad; img.StreamSource = s; img.EndInit();
                b = new FormatConvertedBitmap(img, PixelFormats.Pbgra32, null, 0);
                if (width < b.PixelWidth) b = Shrink(b, width);
            }
            if (tint.HasValue) b = Tint(b, tint.Value);
            if (!b.IsFrozen) b.Freeze();
            lock (cache) { cache[key] = b; }
            return b;
        }

        public static void Clear() { lock (cache) cache.Clear(); }

        /// <summary>Area-average resample on premultiplied pixels: keeps hairlines crisp at any dial size.</summary>
        static BitmapSource Shrink(BitmapSource src, int w)
        {
            int sw = src.PixelWidth, sh = src.PixelHeight, h = Math.Max(1, (int)Math.Round(sh * (double)w / sw));
            var p = new byte[sw * sh * 4]; src.CopyPixels(p, sw * 4, 0);
            var mid = new float[w * sh * 4]; double kx = (double)sw / w, ky = (double)sh / h;
            Parallel.For(0, sh, y =>
            {
                for (int x = 0, d = y * w * 4; x < w; x++, d += 4)
                {
                    double a = x * kx, b = Math.Min(sw, a + kx); float c0 = 0, c1 = 0, c2 = 0, c3 = 0;
                    for (int i = (int)a, q = (y * sw + i) * 4; i < b; i++, q += 4)
                    {
                        if (p[q + 3] == 0) continue;
                        float g = (float)((Math.Min(b, i + 1) - Math.Max(a, i)) / kx);
                        c0 += p[q] * g; c1 += p[q + 1] * g; c2 += p[q + 2] * g; c3 += p[q + 3] * g;
                    }
                    mid[d] = c0; mid[d + 1] = c1; mid[d + 2] = c2; mid[d + 3] = c3;
                }
            });
            var o = new byte[w * h * 4];
            Parallel.For(0, h, y =>
            {
                var row = new float[w * 4]; double a = y * ky, b = Math.Min(sh, a + ky);
                for (int i = (int)a; i < b; i++)
                {
                    float g = (float)((Math.Min(b, i + 1) - Math.Max(a, i)) / ky);
                    if (g > 0) for (int x = 0, q = i * w * 4; x < row.Length; x++) row[x] += mid[q + x] * g;
                }
                for (int x = 0, d = y * w * 4; x < row.Length; x++) o[d + x] = (byte)Math.Min(255, row[x] + .5f);
            });
            return BitmapSource.Create(w, h, 96, 96, PixelFormats.Pbgra32, null, o, w * 4);
        }

        static BitmapSource Tint(BitmapSource src, Color c)
        {
            int w = src.PixelWidth, h = src.PixelHeight; var p = new byte[w * h * 4]; src.CopyPixels(p, w * 4, 0);
            for (int i = 0; i < p.Length; i += 4)
            {
                int a = p[i + 3] * c.A / 255;
                p[i] = (byte)(c.B * a / 255); p[i + 1] = (byte)(c.G * a / 255); p[i + 2] = (byte)(c.R * a / 255); p[i + 3] = (byte)a;
            }
            return BitmapSource.Create(w, h, 96, 96, PixelFormats.Pbgra32, null, p, w * 4);
        }
    }

    /// <summary>One hand: a shadow that always falls the same way, plus steel re-lit as it turns.</summary>
    class Hand
    {
        public readonly string Kind; public Rect Box; public double Pad;
        public readonly RotateTransform Turn = new RotateTransform();
        public readonly ContainerVisual Shadow = new ContainerVisual(), Body = new ContainerVisual();
        public readonly DrawingVisual ShadowImg = new DrawingVisual(), A = new DrawingVisual(), B = new DrawingVisual();
        public int Step = -1;
        public Hand(string kind)
        {
            Kind = kind; Shadow.Children.Add(ShadowImg); Body.Children.Add(A); Body.Children.Add(B);
            ShadowImg.Transform = Turn; Body.Transform = Turn;
        }
        public Rect Padded { get { var r = Box; r.Inflate(Pad, Pad); return r; } }
    }

    /// <summary>The live clock. Only transforms change between frames, so the GPU does the work.</summary>
    class ClockView : FrameworkElement
    {
        readonly ContainerVisual root = new ContainerVisual(), dial = new ContainerVisual();
        readonly DrawingVisual back = new DrawingVisual(), markers = new DrawingVisual();
        readonly MatrixTransform place = new MatrixTransform();
        readonly Hand[] hands = { new Hand("hour"), new Hand("minute"), new Hand("second") };
        readonly DispatcherTimer beat;
        Settings cfg; double unit, builtDpi; bool night, sweeping; string face; int generation;
        public Func<DateTime> Now = delegate { return DateTime.Now; };
        public bool BurnInShift, Live = true;

        public ClockView(Settings s)
        {
            cfg = s; ClipToBounds = true;
            root.Children.Add(back); root.Children.Add(dial); dial.Transform = place; dial.Children.Add(markers);
            foreach (Hand h in hands) { dial.Children.Add(h.Shadow); dial.Children.Add(h.Body); }
            RenderOptions.SetBitmapScalingMode(root, BitmapScalingMode.Linear);
            AddVisualChild(root);
            beat = new DispatcherTimer(DispatcherPriority.Render); beat.Tick += delegate { Tick(); Schedule(); };
            Loaded += delegate { if (unit <= 0 || Dpi() != builtDpi) Rebuild(); Start(); };
            Unloaded += delegate { Stop(); };
            SizeChanged += delegate { Rebuild(); };
        }
        protected override int VisualChildrenCount { get { return 1; } }
        protected override Visual GetVisualChild(int i) { return root; }

        public void Apply(Settings s) { cfg = s; Rebuild(); if (IsLoaded) { Stop(); Start(); } }
        void Start()
        {
            if (!Live) return;
            if (cfg.Movement == "Smooth") { if (!sweeping) { sweeping = true; CompositionTarget.Rendering += Frame; } }
            else Schedule();
        }
        public void Stop() { beat.Stop(); if (sweeping) { sweeping = false; CompositionTarget.Rendering -= Frame; } }
        void Frame(object o, EventArgs e) { Tick(); }
        void Schedule()
        {
            double period = cfg.Movement == "Quartz" ? 1000 : 125;      // 28,800 beats per hour = 8 per second
            double left = period - Now().TimeOfDay.TotalMilliseconds % period;
            beat.Interval = TimeSpan.FromMilliseconds(Math.Max(1, left + 1)); beat.Start();
        }

        double Dpi()
        {
            PresentationSource p = PresentationSource.FromVisual(this);
            return p == null || p.CompositionTarget == null ? 1 : p.CompositionTarget.TransformToDevice.M11;
        }
        int Px(double units) { return Math.Max(1, (int)Math.Round(units * unit * Dpi())); }

        public void Rebuild()
        {
            double w = ActualWidth, h = ActualHeight; if (w < 2 || h < 2) return;
            night = cfg.IsNight(); face = cfg.Face; generation++; builtDpi = Dpi();
            unit = Math.Min(w, h) * cfg.DialFraction() / 2000;
            DialColor c = cfg.DialColor();
            using (DrawingContext dc = back.RenderOpen())
                dc.DrawRectangle(night ? Brushes.Black : new SolidColorBrush(c.Back), null, new Rect(0, 0, w, h));
            Color lume = cfg.LumeColor(); var full = new Rect(-Art.Half, -Art.Half, 2 * Art.Half, 2 * Art.Half); int fw = Px(2 * Art.Half);
            using (DrawingContext dc = markers.RenderOpen())
            {
                dc.DrawImage(Art.Get(face, "print", fw, night ? Color.FromRgb(74, 77, 82) : c.Print), full);
                if (!night) dc.DrawImage(Art.Get(face, "relief", fw, null), full);
                dc.DrawImage(Art.Get(face, night ? "markers_night" : "markers", fw, null), full);
                if (night) dc.DrawImage(Art.Get(face, "markers_lume", fw, lume), full);
            }
            FaceInfo fi = FaceInfo.Load(face);
            for (int i = 0; i < 3; i++)
            {
                Hand hd = hands[i]; hd.Box = fi.Box[i]; hd.Pad = fi.Pad; hd.Step = -1;
                hd.Shadow.Transform = new TranslateTransform(fi.Shadow.X, fi.Shadow.Y);
                using (DrawingContext dc = hd.ShadowImg.RenderOpen())
                    if (!night) dc.DrawImage(Art.Get(face, hd.Kind + "_shadow", Px(hd.Padded.Width), null), hd.Padded);
                if (!night) continue;
                hd.B.Opacity = 1;
                using (DrawingContext dc = hd.A.RenderOpen()) dc.DrawImage(Art.Get(face, hd.Kind + "_night", Px(hd.Box.Width), null), hd.Box);
                using (DrawingContext dc = hd.B.RenderOpen()) dc.DrawImage(Art.Get(face, hd.Kind + "_lume", Px(hd.Padded.Width), lume), hd.Padded);
            }
            Tick();
            if (!night && Live) Preload(generation, face, Px(hands[2].Box.Width));
        }

        /// <summary>Decode the second hand's light steps off the UI thread so the sweep never hitches.</summary>
        void Preload(int gen, string f, int width)
        {
            ThreadPool.QueueUserWorkItem(delegate
            {
                for (int i = 0; i < Art.Steps && gen == generation; i++) Art.Get(f, "second_" + i.ToString("00"), width, null);
            });
        }

        void Tick()
        {
            if (unit <= 0) return;
            if (cfg.IsNight() != night) { Rebuild(); return; }
            DateTime t = Now(); double ms = t.TimeOfDay.TotalMilliseconds, s = ms / 1000;
            if (cfg.Movement == "Quartz") s = Math.Floor(s + .002);
            else if (cfg.Movement == "Mechanical") s = Math.Floor(s * 8 + .02) / 8;
            Set(hands[0], s / 43200 * 360); Set(hands[1], s / 3600 * 360); Set(hands[2], s / 60 * 360);
            double cx = ActualWidth / 2, cy = ActualHeight / 2;
            if (BurnInShift)
            {   // slow drift, whole device pixels only, never repeats on the hour
                double d = Dpi(), a = Math.Min(ActualWidth, ActualHeight) * .014, m = ms / 60000;
                cx += Math.Round(a * Math.Sin(m * 2 * Math.PI / 37) * d) / d; cy += Math.Round(a * Math.Cos(m * 2 * Math.PI / 23) * d) / d;
            }
            var want = new Matrix(unit, 0, 0, unit, cx, cy); if (place.Matrix != want) place.Matrix = want;
        }

        void Set(Hand h, double angle)
        {
            angle %= 360; if (h.Turn.Angle != angle) h.Turn.Angle = angle;
            if (night) return;
            double p = angle / 360 * Art.Steps; int i = (int)p; double mix = p - i;
            if (i != h.Step)
            {
                h.Step = i; int w = Px(h.Box.Width);
                using (DrawingContext dc = h.A.RenderOpen()) dc.DrawImage(Art.Get(face, h.Kind + "_" + (i % Art.Steps).ToString("00"), w, null), h.Box);
                using (DrawingContext dc = h.B.RenderOpen()) dc.DrawImage(Art.Get(face, h.Kind + "_" + ((i + 1) % Art.Steps).ToString("00"), w, null), h.Box);
            }
            h.B.Opacity = mix;
        }
    }

    class FaceInfo
    {
        public Rect[] Box = new Rect[3]; public double Pad; public Vector Shadow;
        static readonly Dictionary<string, FaceInfo> all = new Dictionary<string, FaceInfo>();
        /// <summary>faces.txt is written by the build from faces.json: face kind x0 y0 x1 y1 pad sx sy</summary>
        public static FaceInfo Load(string face)
        {
            if (all.Count == 0)
                using (var r = new StreamReader(Art.Open("faces.txt")))
                    for (string l; (l = r.ReadLine()) != null; )
                    {
                        string[] p = l.Split(' '); if (p.Length < 9) continue;
                        double[] v = Array.ConvertAll(new ArraySegment<string>(p, 2, 7).ToArr(), delegate(string x) { return double.Parse(x, System.Globalization.CultureInfo.InvariantCulture); });
                        FaceInfo f; if (!all.TryGetValue(p[0], out f)) all[p[0]] = f = new FaceInfo();
                        f.Box[Array.IndexOf(new[] { "hour", "minute", "second" }, p[1])] = new Rect(new Point(v[0], -v[3]), new Point(v[2], -v[1]));
                        f.Pad = v[4]; f.Shadow = new Vector(v[5], v[6]);
                    }
            return all[face];
        }
    }
    static class Ext
    {
        public static T[] ToArr<T>(this ArraySegment<T> s) { var r = new T[s.Count]; Array.Copy(s.Array, s.Offset, r, 0, s.Count); return r; }
    }
}
