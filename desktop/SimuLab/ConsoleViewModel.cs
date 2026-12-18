using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using System.Text.Json;
namespace SimuLab;
public partial class ConsoleViewModel(Api api) : ObservableObject
{
    [ObservableProperty]
    string address = "http://localhost:8000";
    [ObservableProperty]
    string status = "Waiting for API";
    [ObservableProperty]
    string reading = "No sample";
    [ObservableProperty]
    string notification = "";
    [ObservableProperty]
    string[] names = [];
    [ObservableProperty]
    string? selected;
    [ObservableProperty]
    int gridSize = 65;
    [ObservableProperty]
    int conductivity = 205;
    [ObservableProperty]
    int window = 60;
    [ObservableProperty]
    double[] points = [];
    [ObservableProperty]
    double[] grid = [];
    [ObservableProperty]
    Run[] runs = [];
    [ObservableProperty]
    Run? chosen;
    [ObservableProperty]
    string message = "";
    [ObservableProperty]
    string progress = "";
    Snapshot? snapshot;
    double last;
    readonly Queue<double> history = new();
    partial void OnSelectedChanged(string? value)
    {
        history.Clear();
        last = 0;
        Points = [];
    }
    public void Apply(Snapshot data)
    {
        snapshot = data;
        var keys = data.Devices.Select(d => d.Name).ToArray();
        if (!Names.SequenceEqual(keys))
        {
            Names = keys;
            Selected = keys.FirstOrDefault();
        }
        Status = "Connected · synthetic telemetry";
        Notification = string.Join(" | ", data.Latest.Where(x => x.Value.Result.Severity != "normal")
                                              .Select(x => x.Key + " " + x.Value.Result.Reason));
        Progress = data.Run is Run r ? $"#{r.Id} · {r.Status} · step {r.Step} · {r.Peak:F2} °C" : "Idle";
        var d = data.Devices.FirstOrDefault(x => x.Name == Selected);
        if (d == null)
            return;
        Reading = d.State;
        if (Selected != null && data.Latest.TryGetValue(Selected, out var sample))
        {
            Reading = $"{d.State}   {sample.Value:F3} {d.Unit}   Health {sample.Result.Health}%";
            if (sample.Ts != last && sample.Value is double v)
            {
                last = sample.Ts;
                history.Enqueue(v);
                if (history.Count > 240)
                    history.Dequeue();
            }
            Points = history.TakeLast(Window).ToArray();
        }
    }
    async Task Guard(Func<Task> action)
    {
        try
        {
            await action();
        }
        catch (Exception e)
        {
            Status = "Request failed · " + e.Message;
        }
    }
    [RelayCommand]
    Task Refresh() => Guard(async () => Apply(await api.Request<Snapshot>(Address, "state")));
    [RelayCommand]
    Task Toggle() => Guard(async () =>
                           {
                               var d = snapshot?.Devices.FirstOrDefault(x => x.Name == Selected);
                               if (d != null)
                                   await api.Request<Instrument>(Address, "devices/" + Uri.EscapeDataString(d.Name),
                                                                 d.Config with { Connected = !d.Config.Connected },
                                                                 true);
                           });
    [RelayCommand]
    Task Start() => Guard(async () =>
                          {
                              var r = await api.Request<Run>(
                                  Address, "runs", new { n = GridSize, k = Conductivity, name = "Desktop plate" });
                              Message = $"Started #{r.Id}";
                          });
    [RelayCommand]
    Task Stop() => Guard(async () =>
                         {
                             if (snapshot?.Run is Run r)
                                 await api.Request<Run>(Address, $"runs/{r.Id}/stop", new {});
                         });
    [RelayCommand]
    Task Browse() => Guard(async () =>
                           {
                               Runs = await api.Request<Run[]>(Address, "runs");
                               Chosen = Runs.FirstOrDefault();
                           });
    [RelayCommand]
    Task Inspect() => Guard(async () =>
                            {
                                if (Chosen != null)
                                    Grid = (await api.Request<Field>(Address, $"runs/{Chosen.Id}/frame")).Grid;
                            });
    [RelayCommand]
    Task Export() => Guard(async () =>
                           {
                               var file = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),
                                                       $"simulab-{Guid.NewGuid():N}.json");
                               var rows = await api.Request<JsonElement>(Address, "samples?limit=1000");
                               await File.WriteAllTextAsync(file, rows.GetRawText());
                               Message = "Saved " + file;
                           });
}
