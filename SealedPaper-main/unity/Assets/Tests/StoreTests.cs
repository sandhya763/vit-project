using NUnit.Framework;
using SealedPaper;
using UnityEngine;

public class StoreTests {
    [Test] public void UpdatesStatusAndIgnoresDuplicates() {
        var s = new Store();
        var json = "{\"type\":\"distribution.updated\",\"event_id\":\"1\",\"centre_id\":\"C1\",\"status\":\"sent\"}";
        Assert.IsTrue(s.Apply(json));
        Assert.IsFalse(s.Apply(json));
        Assert.AreEqual("sent", s.centres["C1"].Status("distribution"));
    }
    [Test] public void AlertsAndBadInput() {
        var s = new Store();
        Assert.IsFalse(s.Apply("not json"));
        s.Apply("{\"type\":\"alert.access\",\"centre_id\":\"C1\",\"message\":\"m\"}");
        Assert.AreEqual(1, s.alerts.Count);
    }
    [Test] public void InconclusiveNamesNoCentre() {
        var f = JsonUtility.FromJson<Findings>("{\"assessment\":{\"outcome\":\"Inconclusive\"},\"matches\":[{\"centre_id\":\"C1\"}]}");
        Assert.IsNull(f.SupportedCentre());
    }
    [Test] public void BackoffIsCapped() => Assert.AreEqual(30, Net.Delay(20));
}
