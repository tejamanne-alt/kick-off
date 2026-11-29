// Writes the game's own music loops and sound effects as 16-bit WAV files, for the promo video's soundtrack
// (marketing/promo/compose.py). The generators are the game's, compiled unchanged: what plays here is what plays in the game.
//   dotnet run -c Release --project tools/promo_audio -- <out dir> [Street Market ...]
// Writes music_<Soundscape>.wav (Florida's loop for that place, interleaved stereo) for each soundscape named (Street by
// default) and sfx_<Name>.wav (mono) for every sound effect, all at the game's rate (Synth.SampleRate).
using System;
using System.IO;
using DribbleToSchool.Audio;

static class PromoAudio
{
    static void Write(string path, float[] samples, int channels)
    {
        using var f = new BinaryWriter(File.Create(path));
        int rate = Synth.SampleRate, bytes = samples.Length * 2;
        f.Write("RIFF".ToCharArray()); f.Write(36 + bytes); f.Write("WAVE".ToCharArray());
        f.Write("fmt ".ToCharArray()); f.Write(16); f.Write((short)1); f.Write((short)channels);
        f.Write(rate); f.Write(rate * channels * 2); f.Write((short)(channels * 2)); f.Write((short)16);
        f.Write("data".ToCharArray()); f.Write(bytes);
        foreach (var s in samples) f.Write((short)Math.Round(Math.Clamp(s, -1f, 1f) * 32767f));
    }

    static void Main(string[] args)
    {
        if (args.Length < 1) { Console.Error.WriteLine("usage: promo_audio <out dir> [Soundscape ...]"); Environment.Exit(2); }
        string dir = args[0];
        Directory.CreateDirectory(dir);
        var scapes = args.Length > 1 ? args[1..] : new[] { "Street" };
        foreach (var name in scapes)
        {
            var scape = (Soundscape)Enum.Parse(typeof(Soundscape), name);
            var music = MusicGenerator.Generate(scape, MusicCountry.Florida);
            string path = Path.Combine(dir, $"music_{name}.wav");
            Write(path, music, MusicGenerator.Channels);
            Console.WriteLine($"{path}: {music.Length / MusicGenerator.Channels / (double)Synth.SampleRate:F2} s");
        }
        foreach (var kv in SoundBank.BuildAll())
        {
            string path = Path.Combine(dir, $"sfx_{kv.Key}.wav");
            Write(path, kv.Value, 1);
        }
        Console.WriteLine($"{SoundBank.BuildAll().Count} sound effects");
    }
}
