using System.Collections.Generic;
using System.Linq;

namespace NewMod.Conversations;

// Terraria-free view of the progression facts sent to the model. The game fills it from live
// globals (ConversationRuntime.Snapshot); tests and offline experiments construct it directly,
// so both render exactly the same world-facts text.
public enum PlayerBiome { ForestOrUnderground, Jungle, Snow, Desert, Dungeon, Underworld }

public sealed record WorldState(
    bool Day,
    PlayerBiome Biome,
    bool Hardmode,
    bool EyeOfCthulhu,
    bool WorldEvilBoss,
    bool Skeletron,
    bool Destroyer,
    bool Twins,
    bool SkeletronPrime,
    bool Plantera,
    bool Golem,
    bool LunaticCultist,
    bool MoonLord);

public static class WorldFacts
{
    // Progression ladder by tier. The next tier is offered only once every boss in the current
    // tier is defeated (Plantera requires all three mechanical bosses). Wall of Flesh counts as
    // defeated once the world is in Hardmode.
    public static IReadOnlyList<IReadOnlyList<(string Name, bool Defeated)>> Ladder(WorldState s) => new[]
    {
        new[] { ("Eye of Cthulhu", s.EyeOfCthulhu) },
        new[] { ("world evil boss", s.WorldEvilBoss) },
        new[] { ("Skeletron", s.Skeletron) },
        new[] { ("Wall of Flesh", s.Hardmode) },
        new[] { ("The Destroyer", s.Destroyer), ("The Twins", s.Twins), ("Skeletron Prime", s.SkeletronPrime) },
        new[] { ("Plantera", s.Plantera) },
        new[] { ("Golem", s.Golem) },
        new[] { ("Lunatic Cultist", s.LunaticCultist) },
        new[] { ("Moon Lord", s.MoonLord) },
    };

    public static IReadOnlyList<string> Defeated(WorldState s) =>
        Ladder(s).SelectMany(tier => tier).Where(b => b.Defeated && b.Name != "Wall of Flesh").Select(b => b.Name).ToList();

    public static IReadOnlyList<string> NextChallenges(WorldState s)
    {
        var ladder = Ladder(s);
        int highest = -1;
        for (int i = 0; i < ladder.Count; i++) if (ladder[i].Any(b => b.Defeated)) highest = i;
        var allowed = new List<string>();
        for (int i = 0; i <= highest; i++) allowed.AddRange(ladder[i].Where(b => !b.Defeated).Select(b => b.Name));
        bool tierComplete = highest < 0 || ladder[highest].All(b => b.Defeated);
        if (tierComplete && highest + 1 < ladder.Count) allowed.AddRange(ladder[highest + 1].Where(b => !b.Defeated).Select(b => b.Name));
        return allowed;
    }

    public static string Render(WorldState state)
    {
        var next = NextChallenges(state);
        // bool.ToString() yields "True"/"False", matching the original interpolation of Main.hardMode.
        return $"Time: {(state.Day ? "day" : "night")}. Biome: {BiomeName(state.Biome)}. Hardmode: {state.Hardmode}. Defeated bosses: {string.Join(", ", Defeated(state))}. Next challenges you may mention: {(next.Count == 0 ? "none" : string.Join(", ", next))}. Do not reveal bosses, enemies or events beyond these.";
    }

    public static string BiomeName(PlayerBiome biome) => biome switch
    {
        PlayerBiome.Jungle => "jungle",
        PlayerBiome.Snow => "snow",
        PlayerBiome.Desert => "desert",
        PlayerBiome.Dungeon => "dungeon",
        PlayerBiome.Underworld => "underworld",
        _ => "forest or underground",
    };
}
