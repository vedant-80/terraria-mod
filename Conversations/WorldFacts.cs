using System.Collections.Generic;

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
    bool AnyMechanicalBoss,
    bool Plantera,
    bool Golem,
    bool MoonLord);

public static class WorldFacts
{
    public static string Render(WorldState state)
    {
        var defeated = new List<string>();
        if (state.EyeOfCthulhu) defeated.Add("Eye of Cthulhu");
        if (state.WorldEvilBoss) defeated.Add("world evil boss");
        if (state.Skeletron) defeated.Add("Skeletron");
        if (state.AnyMechanicalBoss) defeated.Add("a mechanical boss");
        if (state.Plantera) defeated.Add("Plantera");
        if (state.Golem) defeated.Add("Golem");
        if (state.MoonLord) defeated.Add("Moon Lord");
        // bool.ToString() yields "True"/"False", matching the original interpolation of Main.hardMode.
        return $"Time: {(state.Day ? "day" : "night")}. Biome: {BiomeName(state.Biome)}. Hardmode: {state.Hardmode}. Defeated bosses: {string.Join(", ", defeated)}. Do not reveal events or enemies beyond this progression.";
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
