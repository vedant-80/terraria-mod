#if DEBUG
using System;
using Terraria;
using Terraria.ID;
using Terraria.ModLoader;

namespace NewMod.Common;

// Development-only: sets boss progression flags for Experiment 1's in-game demonstrations
// (experiments/e1-helpful-guide/PLAN.md, states S1, S4, S6). Compiled only into Debug builds and
// usable only in single-player. It overwrites the current world's boss flags, so use a throwaway
// world. Not player-facing, so its replies are not localized.
public sealed class ExperimentStateCommand : ModCommand
{
    public override string Command => "e1state";
    public override CommandType Type => CommandType.Chat;
    public override string Usage => "/e1state S1|S4|S6";
    public override string Description => "Debug only: set boss progression to an Experiment 1 demo state.";

    public override void Action(CommandCaller caller, string input, string[] args)
    {
        if (Main.netMode != NetmodeID.SinglePlayer || Main.dedServ)
        {
            caller.Reply("/e1state works in single-player only.");
            return;
        }
        string state = args.Length == 1 ? args[0].ToUpperInvariant() : "";
        bool s4 = state == "S4", s6 = state == "S6";
        if (state != "S1" && !s4 && !s6)
        {
            caller.Reply("Usage: " + Usage);
            return;
        }
        bool early = s4 || s6;
        NPC.downedBoss1 = early;
        NPC.downedBoss2 = early;
        NPC.downedBoss3 = early;
        Main.hardMode = s6; // flag only: does not run Hardmode world generation
        NPC.downedMechBoss1 = false;
        NPC.downedMechBoss2 = s6; // The Twins
        NPC.downedMechBoss3 = false;
        NPC.downedMechBossAny = s6;
        NPC.downedPlantBoss = false;
        NPC.downedGolemBoss = false;
        NPC.downedAncientCultist = false;
        NPC.downedMoonlord = false;
        caller.Reply($"Experiment 1 state {state} applied. Reset the Guide's memory before asking.");
    }
}
#endif
