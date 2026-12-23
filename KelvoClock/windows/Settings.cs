using System;
using System.Collections.Generic;
using System.IO;
using System.Windows.Media;
using Microsoft.Win32;

namespace Kelvo
{
    class DialColor
    {
        public string Name; public Color Back, Print;
        public DialColor(string n, uint back, bool lightPrint)
        { Name = n; Back = Settings.Rgb(back); Print = lightPrint ? Color.FromRgb(244, 245, 247) : Color.FromRgb(8, 8, 9); }
    }

    class Settings
    {
        public string Face = "fine", Dial = "White", Appearance = "Auto", Size = "Classic", Movement = "Mechanical", Lume = "Ice";

        public static Color Rgb(uint v) { return Color.FromRgb((byte)(v >> 16), (byte)(v >> 8), (byte)v); }
        // Keep these two lists in step with ios/Shared/ClockModel.swift
        public static readonly DialColor[] Dials = {
            new DialColor("White", 0xFDFDFD, false), new DialColor("Ivory", 0xF3EBDB, false), new DialColor("Sand", 0xDCC7A3, false),
            new DialColor("Coral", 0xF0A48E, false), new DialColor("Blush", 0xEBC9CC, false), new DialColor("Mint", 0xBFE3D3, false),
            new DialColor("Glacier", 0xBFD3DF, false), new DialColor("Lagoon", 0x1F8F9A, true), new DialColor("Navy", 0x14284B, true),
            new DialColor("Forest", 0x17402F, true), new DialColor("Graphite", 0x3B4046, true), new DialColor("Black", 0x0D0E10, true) };
        public static readonly KeyValuePair<string, Color>[] Lumes = {
            L("Ice", 0x7FE3FF), L("Aqua", 0x35F0D0), L("Green", 0x7CFF8A), L("Lime", 0xC6FF4D), L("Amber", 0xFFB23E),
            L("Red", 0xFF4B3E), L("Rose", 0xFF9CC2), L("Violet", 0xB9A5FF), L("White", 0xF4F7FA) };
        static KeyValuePair<string, Color> L(string n, uint c) { return new KeyValuePair<string, Color>(n, Rgb(c)); }

        public DialColor DialColor() { foreach (var d in Dials) if (d.Name == Dial) return d; return Dials[0]; }
        public Color LumeColor() { foreach (var l in Lumes) if (l.Key == Lume) return l.Value; return Lumes[0].Value; }
        /// <summary>Minute-track diameter as a share of the screen's short side. Classic matches reference image 1, Large image 2.</summary>
        public double DialFraction() { return Size == "Compact" ? .52 : Size == "Large" ? .95 : .79; }

        static DateTime themeAt; static bool themeDark;
        public bool IsNight()
        {
            if (Appearance != "Auto") return Appearance == "Night";
            if ((DateTime.UtcNow - themeAt).TotalSeconds > 5)
            {
                themeAt = DateTime.UtcNow;
                object v = Registry.GetValue(@"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", "AppsUseLightTheme", 1);
                themeDark = v is int && (int)v == 0;
            }
            return themeDark;
        }

        static string FilePath
        {
            get
            {
                return Environment.GetEnvironmentVariable("KELVO_CONFIG") ??
                    Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "KelvoClock", "settings.ini");
            }
        }
        public static Settings Load()
        {
            var s = new Settings();
            try { foreach (string l in File.ReadAllLines(FilePath)) { int i = l.IndexOf('='); if (i > 0) s.Set(l.Substring(0, i), l.Substring(i + 1)); } }
            catch (IOException) { } catch (UnauthorizedAccessException) { }
            return s;
        }
        /// <summary>Unknown keys and values are ignored, so a damaged file can never stop the clock.</summary>
        public void Set(string k, string v)
        {
            switch (k)
            {
                case "face": Pick(ref Face, v, "fine", "bold"); break;
                case "dial": foreach (var d in Dials) if (d.Name == v) Dial = v; break;
                case "appearance": Pick(ref Appearance, v, "Day", "Night", "Auto"); break;
                case "size": Pick(ref Size, v, "Compact", "Classic", "Large"); break;
                case "movement": Pick(ref Movement, v, "Quartz", "Mechanical", "Smooth"); break;
                case "lume": foreach (var l in Lumes) if (l.Key == v) Lume = v; break;
            }
        }
        static void Pick(ref string f, string v, params string[] ok) { if (Array.IndexOf(ok, v) >= 0) f = v; }
        public void Save()
        {
            Directory.CreateDirectory(Path.GetDirectoryName(FilePath));
            File.WriteAllLines(FilePath, new[] { "face=" + Face, "dial=" + Dial, "appearance=" + Appearance, "size=" + Size, "movement=" + Movement, "lume=" + Lume });
        }
        public Settings Copy() { return (Settings)MemberwiseClone(); }
    }
}
