using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Runtime.Versioning;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Interop;
using System.Windows.Markup;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;

[assembly: AssemblyTitle("Kelvo Clock")]
[assembly: AssemblyProduct("Kelvo Clock")]
[assembly: AssemblyVersion("1.0.0.0")]
[assembly: TargetFramework(".NETFramework,Version=v4.8")]

namespace Kelvo
{
    static class Program
    {
        [STAThread]
        static int Main(string[] args)
        {
            string a = args.Length > 0 ? args[0].ToLowerInvariant() : "", mode = a.Length > 1 ? a.Substring(0, 2) : "";
            if (a == "/render") return Render(args);
            if (a == "/renderpanel") return SettingsWindow.Picture(args);
            var app = new Application { ShutdownMode = ShutdownMode.OnExplicitShutdown };
            if (mode == "/s" || mode == "-s") Saver.Show(app, true);
            else if (mode == "/p" || mode == "-p")
            {   // miniature inside the Windows screen saver dialog
                string h = args.Length > 1 ? args[1] : a.Substring(a.IndexOf(':') + 1); long p;
                if (!long.TryParse(h, out p)) return 1;
                Saver.Embed(app, new IntPtr(p));
            }
            else { app.ShutdownMode = ShutdownMode.OnMainWindowClose; app.MainWindow = new SettingsWindow(); app.MainWindow.Show(); }
            return app.Run();
        }

        /// <summary>/render out.png width height HH:mm:ss key=value ...   Used by the image comparison and by marketing shots.</summary>
        static int Render(string[] a)
        {
            var s = new Settings { Appearance = "Day" }; int w = int.Parse(a[2]), h = int.Parse(a[3]); DateTime t = DateTime.Today + TimeSpan.Parse(a[4]);
            for (int i = 5; i < a.Length; i++) { string[] kv = a[i].Split('='); s.Set(kv[0], kv[1]); }
            var v = new ClockView(s) { Live = false, Now = delegate { return t; }, Width = w, Height = h };
            v.Measure(new Size(w, h)); v.Arrange(new Rect(0, 0, w, h)); v.Rebuild();
            var r = new RenderTargetBitmap(w, h, 96, 96, PixelFormats.Pbgra32); r.Render(v);
            var e = new PngBitmapEncoder(); e.Frames.Add(BitmapFrame.Create(r)); using (var f = File.Create(a[1])) e.Save(f);
            return 0;
        }
    }

    static class Native
    {
        [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
        public delegate bool MonitorProc(IntPtr m, IntPtr dc, ref RECT r, IntPtr p);
        [DllImport("user32")] public static extern bool EnumDisplayMonitors(IntPtr dc, IntPtr clip, MonitorProc cb, IntPtr p);
        [DllImport("user32")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint f);
        [DllImport("user32")] public static extern bool GetClientRect(IntPtr h, out RECT r);
        [DllImport("user32")] public static extern bool IsWindow(IntPtr h);
        [DllImport("kernel32")] public static extern uint SetThreadExecutionState(uint f);
    }

    static class Saver
    {
        /// <summary>One window per monitor. As a screen saver any input ends it; opened by hand, only Esc or a click does.</summary>
        public static void Show(Application app, bool saver)
        {
            var rects = new List<Native.RECT>(); var wins = new List<Window>();
            Native.EnumDisplayMonitors(IntPtr.Zero, IntPtr.Zero, delegate(IntPtr m, IntPtr d, ref Native.RECT r, IntPtr p) { rects.Add(r); return true; }, IntPtr.Zero);
            Settings s = Settings.Load(); bool closing = false; DateTime born = DateTime.UtcNow;
            if (!saver) Native.SetThreadExecutionState(0x80000003);        // keep the display awake while the clock is shown
            Action close = delegate
            {
                if (closing) return; closing = true;
                foreach (Window w in wins) w.Close();
                if (saver) app.Shutdown(); else Native.SetThreadExecutionState(0x80000000);
            };
            foreach (Native.RECT r0 in rects)
            {
                Native.RECT r = r0; Point? start = null;
                var w = new Window { WindowStyle = WindowStyle.None, ResizeMode = ResizeMode.NoResize, ShowInTaskbar = false, Topmost = saver, Cursor = Cursors.None,
                    Background = Brushes.Black, Title = "Kelvo Clock", Left = r.L, Top = r.T, Width = 400, Height = 300, Content = new ClockView(s) { BurnInShift = true } };
                w.SourceInitialized += delegate { Native.SetWindowPos(new WindowInteropHelper(w).Handle, IntPtr.Zero, r.L, r.T, r.R - r.L, r.B - r.T, 0x14); };
                w.Loaded += delegate { Native.SetWindowPos(new WindowInteropHelper(w).Handle, IntPtr.Zero, r.L, r.T, r.R - r.L, r.B - r.T, 0x14); };
                w.KeyDown += delegate(object o, KeyEventArgs e) { if (saver || e.Key == Key.Escape) close(); };
                w.MouseDown += delegate { close(); };
                w.MouseMove += delegate(object o, MouseEventArgs e)
                {
                    if (!saver || (DateTime.UtcNow - born).TotalMilliseconds < 600) return;
                    Point p = e.GetPosition(w); if (start == null) start = p; else if ((p - start.Value).Length > 8) close();
                };
                w.Closed += delegate { close(); };
                wins.Add(w);
            }
            foreach (Window w in wins) w.Show();
            if (wins.Count > 0) wins[0].Activate();
        }

        public static void Embed(Application app, IntPtr parent)
        {
            Native.RECT r; if (!Native.GetClientRect(parent, out r)) { app.Shutdown(); return; }
            var src = new HwndSource(new HwndSourceParameters("Kelvo") { ParentWindow = parent, WindowStyle = 0x50000000, PositionX = 0, PositionY = 0, Width = r.R, Height = r.B });
            src.RootVisual = new ClockView(Settings.Load());
            var t = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(400) };
            t.Tick += delegate { if (!Native.IsWindow(parent)) app.Shutdown(); }; t.Start();
            src.Disposed += delegate { app.Shutdown(); };
        }
    }

    /// <summary>The settings are one sentence on a surface the colour of the dial. Each underlined word opens its choices below.</summary>
    class SettingsWindow : Window
    {
        readonly Settings s = Settings.Load(); readonly ClockView view; readonly Grid g; string topic = "face";
        readonly Dictionary<string, RadioButton> words = new Dictionary<string, RadioButton>();
        T Find<T>(string n) where T : class { return (T)g.FindName(n); }

        public SettingsWindow()
        {
            Title = "Kelvo Clock"; Width = 1100; Height = 860; MinWidth = 760; MinHeight = 600; WindowStartupLocation = WindowStartupLocation.CenterScreen;
            UseLayoutRounding = true;
            using (Stream x = Art.Open("Settings.xaml")) g = (Grid)XamlReader.Load(x);
            Content = g; view = new ClockView(Shown()); Find<Border>("Preview").Child = view;

            var a = Find<Panel>("Line1"); var b = Find<Panel>("Line2");
            Say(a, "A "); Word(a, "face"); Say(a, " face on "); Word(a, "dial"); Say(a, ", shown "); Word(a, "appearance"); Say(a, " at "); Word(a, "size"); Say(a, " size.");
            Say(b, "It "); Word(b, "movement"); Say(b, " and glows "); Word(b, "lume"); Say(b, " in the dark.");
            Paint(); Offer();
            Find<Button>("Full").Click += delegate { Saver.Show(Application.Current, false); };
            Find<Button>("Install").Click += delegate { Install(); };
        }

        static void Say(Panel p, string t) { p.Children.Add(new TextBlock { Text = t, Margin = new Thickness(0, 2, 0, 0) }); }
        void Word(Panel p, string key)
        {
            var b = new RadioButton { Style = (Style)g.Resources["Word"], GroupName = "topic", IsChecked = key == topic };
            b.Checked += delegate { topic = key; Paint(); Offer(); view.Apply(Shown()); };
            words[key] = b; p.Children.Add(b);
        }

        string Value(string key)
        {
            switch (key) { case "face": return s.Face; case "dial": return s.Dial; case "appearance": return s.Appearance; case "size": return s.Size; case "movement": return s.Movement; default: return s.Lume; }
        }
        /// <summary>How a stored value reads inside the sentence.</summary>
        static string Phrase(string v)
        {
            switch (v)
            {
                case "Day": return "by day"; case "Night": return "by night"; case "Auto": return "in step with Windows";
                case "Quartz": return "ticks once a second"; case "Mechanical": return "beats eight times a second"; case "Smooth": return "glides without a beat";
                default: return v.ToLowerInvariant();
            }
        }
        /// <summary>While you choose the glow the clock is shown at night, and while you choose the dial it is shown by day.</summary>
        Settings Shown()
        {
            Settings t = s.Copy(); if (topic == "lume") t.Appearance = "Night"; else if (topic == "dial") t.Appearance = "Day"; return t;
        }
        void Paint()
        {
            bool night = Shown().IsNight(); DialColor d = s.DialColor(); Color ink = night ? Color.FromRgb(214, 217, 221) : d.Print;
            g.Resources["Ground"] = new SolidColorBrush(night ? Colors.Black : d.Back); g.Resources["Ink"] = new SolidColorBrush(ink);
            g.Resources["Accent"] = new SolidColorBrush(night ? s.LumeColor() : ink); g.Resources["Edge"] = new SolidColorBrush(Color.FromArgb(90, ink.R, ink.G, ink.B));
            foreach (var w in words)
            {
                w.Value.Content = Phrase(Value(w.Key));
                AutomationProperties.SetName(w.Value, (w.Key == "lume" ? "night glow" : w.Key) + ": " + Phrase(Value(w.Key)));
            }
        }
        void Offer()
        {
            Find<Panel>("Choices").Children.Clear();
            switch (topic)
            {
                case "dial": foreach (DialColor d in Settings.Dials) Choice(d.Name, d.Back); break;
                case "lume": foreach (var l in Settings.Lumes) Choice(l.Key, l.Value); break;
                case "face": Choice("fine", null); Choice("bold", null); break;
                case "appearance": Choice("Day", null); Choice("Night", null); Choice("Auto", null); break;
                case "size": Choice("Compact", null); Choice("Classic", null); Choice("Large", null); break;
                case "movement": Choice("Quartz", null); Choice("Mechanical", null); Choice("Smooth", null); break;
            }
        }
        void Choice(string value, Color? c)
        {
            string key = topic, label = Phrase(value); label = char.ToUpperInvariant(label[0]) + label.Substring(1);
            var b = new RadioButton { Style = (Style)g.Resources[c.HasValue ? "Marker" : "Choice"], GroupName = "choice", IsChecked = Value(key) == value };
            AutomationProperties.SetName(b, label);
            if (c.HasValue) { b.ToolTip = label; b.Background = new SolidColorBrush(c.Value); } else b.Content = label;
            b.Checked += delegate { s.Set(key, value); Paint(); view.Apply(Shown()); try { s.Save(); } catch (Exception e) { MessageBox.Show(this, "Your settings could not be saved: " + e.Message, Title); } };
            Find<Panel>("Choices").Children.Add(b);
        }

        /// <summary>/renderpanel out.png width height topic   Draws the settings without showing a window.</summary>
        public static int Picture(string[] a)
        {
            var w = new SettingsWindow(); int x = int.Parse(a[2]), y = int.Parse(a[3]); w.words[a[4]].IsChecked = true; w.view.Live = false; w.view.Now = delegate { return DateTime.Today.AddSeconds(36576); };
            var root = w.g; w.Content = null; root.Width = x; root.Height = y; root.Measure(new Size(x, y)); root.Arrange(new Rect(0, 0, x, y)); root.UpdateLayout(); w.view.Rebuild();
            var r = new RenderTargetBitmap(x, y, 96, 96, PixelFormats.Pbgra32); r.Render(root);
            var e = new PngBitmapEncoder(); e.Frames.Add(BitmapFrame.Create(r)); using (var f = File.Create(a[1])) e.Save(f);
            return 0;
        }

        /// <summary>Copies the app to a permanent place, then opens Windows' own screen saver dialog with it selected.</summary>
        void Install()
        {
            try
            {
                string dir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", "KelvoClock");
                string me = Assembly.GetExecutingAssembly().Location, to = Path.Combine(dir, "Kelvo Clock.scr");
                Directory.CreateDirectory(dir);
                if (!string.Equals(me, to, StringComparison.OrdinalIgnoreCase)) File.Copy(me, to, true);
                Process.Start(Path.Combine(Environment.SystemDirectory, "rundll32.exe"), "desk.cpl,InstallScreenSaver " + to);
            }
            catch (Exception e) { MessageBox.Show(this, "The screen saver could not be installed: " + e.Message, Title); }
        }
    }
}
