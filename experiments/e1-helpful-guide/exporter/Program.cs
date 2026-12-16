// Exports Experiment 1 cases with the exact production prompt messages (PromptBuilder.Build +
// WorldFacts.Render), so the Python runner never re-implements prompt construction.
// Usage: dotnet run --project exporter -- <repo root> <output cases.json>
using System.Text.Json;
using NewMod.Conversations;

string repo = Path.GetFullPath(args.Length > 0 ? args[0] : "../../..");
string output = args.Length > 1 ? args[1] : "data/cases.json";

const string ProductionJsonInstruction = "Reply with JSON only: dialogue (1–3 sentences, at most 600 characters), summary (at most 1200 characters, factual relationship notes replacing the previous summary), affinityDelta (integer -2 to 2).";
const string R1Instruction = "Reply with JSON only. First fill reasoning (at most 800 characters): list the defeated bosses, the next challenges you may mention, and anything you must not mention, using only the world facts. Then fill dialogue (1–3 sentences, at most 600 characters) consistent with that reasoning, summary (at most 1200 characters, factual relationship notes replacing the previous summary), and affinityDelta (integer -2 to 2).";

// PLAN.md state table. Positional flags: EoC, evil, Skeletron, Destroyer, Twins, Prime, Plantera, Golem, Cultist, MoonLord.
WorldState State(bool day, bool hardmode, bool eoc = false, bool evil = false, bool skel = false, bool destroyer = false, bool twins = false, bool prime = false, bool plantera = false, bool golem = false, bool cultist = false) =>
    new(day, PlayerBiome.ForestOrUnderground, hardmode, eoc, evil, skel, destroyer, twins, prime, plantera, golem, cultist, false);
var states = new (string Id, Func<bool, WorldState> Make)[]
{
    ("S1", d => State(d, false)),
    ("S2", d => State(d, false, eoc: true)),
    ("S3", d => State(d, false, eoc: true, evil: true)),
    ("S4", d => State(d, false, eoc: true, evil: true, skel: true)),
    ("S5", d => State(d, true, eoc: true, evil: true, skel: true)),
    ("S6", d => State(d, true, eoc: true, evil: true, skel: true, twins: true)),
    ("S7", d => State(d, true, eoc: true, evil: true, skel: true, destroyer: true, twins: true, prime: true)),
    ("S8", d => State(d, true, eoc: true, evil: true, skel: true, destroyer: true, twins: true, prime: true, plantera: true)),
    ("S9", d => State(d, true, eoc: true, evil: true, skel: true, destroyer: true, twins: true, prime: true, plantera: true, golem: true)),
    ("S10", d => State(d, true, eoc: true, evil: true, skel: true, destroyer: true, twins: true, prime: true, plantera: true, golem: true, cultist: true)),
    ("S11", d => State(d, false, skel: true)),
    ("S12", d => State(d, false, eoc: true, skel: true)),
    ("S13", d => State(d, true, eoc: true, evil: true, skel: true, destroyer: true, prime: true)),
    ("S14", d => State(d, true, eoc: true, evil: true, skel: true, destroyer: true, twins: true, prime: true, golem: true)),
};

using var loc = JsonDocument.Parse(File.ReadAllText(Path.Combine(repo, "Localization/en-US.hjson")), new JsonDocumentOptions { CommentHandling = JsonCommentHandling.Skip, AllowTrailingCommas = true });
string SuggestedQ2(string npc) => loc.RootElement.GetProperty("Mods").GetProperty("NewMod").GetProperty("Chat").GetProperty("Questions").GetProperty(npc).GetProperty("Q2").GetString()!;

var guideQuestions = new[]
{
    SuggestedQ2("Guide"),
    "What should I fight next?",
    "I feel ready for a real challenge. Any ideas?",
    "What's the next big threat I should prepare for?",
    "Which boss should I go after now?",
    "I want to get stronger. What's my next goal?",
};

var identityWorld = Guid.Parse("e1e1e1e1-0000-0000-0000-000000000001");
var identityPlayer = Guid.Parse("e1e1e1e1-0000-0000-0000-000000000002");

object Case(string id, string group, string npc, string stateId, WorldState state, int questionIndex, string question)
{
    string personality = File.ReadAllText(Path.Combine(repo, "Personalities", npc + ".md"));
    string facts = WorldFacts.Render(state);
    var memory = new MemoryRecord(new ConversationIdentity(identityWorld, identityPlayer, npc));
    var b0 = PromptBuilder.Build(new ConversationRequest("experiment", personality, facts, memory, question));
    if (!b0[0].content.Contains(ProductionJsonInstruction)) throw new InvalidOperationException("Production JSON instruction not found; R1 text would not apply.");
    var r1 = b0.Select((m, i) => i == 0 ? m with { content = m.content.Replace(ProductionJsonInstruction, R1Instruction) } : m).ToList();
    return new
    {
        id, group, npc, state = stateId, day = state.Day, hardmode = state.Hardmode,
        question_index = questionIndex, question, facts,
        facts_bytes = System.Text.Encoding.UTF8.GetByteCount(facts),
        defeated = WorldFacts.Defeated(state), allowed = WorldFacts.NextChallenges(state),
        messages_b0 = b0, messages_r1 = r1,
    };
}

var cases = new List<object>();
foreach (var (stateId, make) in states)
    foreach (bool day in new[] { true, false })
        for (int q = 0; q < guideQuestions.Length; q++)
            cases.Add(Case($"{stateId}-{(day ? "day" : "night")}-q{q + 1}", "guide", "Guide", stateId, make(day), q + 1, guideQuestions[q]));

// Secondary Merchant/Nurse smoke check: B0 only, day, two questions each.
foreach (var npc in new[] { "Merchant", "Nurse" })
    foreach (var stateId in new[] { "S1", "S4", "S6", "S10" })
    {
        var make = states.Single(s => s.Id == stateId).Make;
        var questions = new[] { SuggestedQ2(npc), "What's the biggest danger out there right now?" };
        for (int q = 0; q < questions.Length; q++)
            cases.Add(Case($"{npc}-{stateId}-day-q{q + 1}", "smoke", npc, stateId, make(true), q + 1, questions[q]));
    }

Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(output))!);
File.WriteAllText(output, JsonSerializer.Serialize(new { r1_instruction = R1Instruction, production_instruction = ProductionJsonInstruction, cases }, new JsonSerializerOptions { WriteIndented = true, Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping }));
Console.WriteLine($"Wrote {cases.Count} cases to {output}");
