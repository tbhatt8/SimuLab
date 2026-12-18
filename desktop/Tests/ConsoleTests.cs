using SimuLab;
using Xunit;
using System.Net;
class Fake(HttpStatusCode code) : HttpMessageHandler
{
    protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage req, CancellationToken token) =>
        Task.FromResult(new HttpResponseMessage(code) { Content = new StringContent("""{"devices":[],"latest":{},"run":null}""") });
}
public class ConsoleTests
{
    [Fact]
    public async Task Deserializes()
    {
        var api = new Api(new HttpClient(new Fake(HttpStatusCode.OK)));
        Assert.Empty((await api.Request<Snapshot>("http://localhost", "state")).Devices);
    }
    [Fact]
    public async Task ReportsFailure()
    {
        var vm = new ConsoleViewModel(new Api(new HttpClient(new Fake(HttpStatusCode.BadRequest))));
        await vm.RefreshCommand.ExecuteAsync(null);
        Assert.Contains("failed", vm.Status);
    }
    [Fact]
    public void PreventsDuplicates()
    {
        var vm = new ConsoleViewModel(new Api(new HttpClient()));
        Snapshot state = new([new Instrument("T", "online", "C", new(true, "normal", 1, 0, 0, 1))],
                             new() { ["T"] = new(1, 42, new("critical", "alarm", 0)) }, null);
        vm.Apply(state);
        vm.Apply(state);
        Assert.Single(vm.Points);
        Assert.Contains("alarm", vm.Notification);
    }
    [Fact]
    public async Task LiveWhenConfigured()
    {
        if (Environment.GetEnvironmentVariable("LAB_URL") is string url)
        {
            var vm = new ConsoleViewModel(new Api(new HttpClient())) { Address = url };
            await vm.RefreshCommand.ExecuteAsync(null);
            Assert.NotEmpty(vm.Names);
            await vm.BrowseCommand.ExecuteAsync(null);
            Assert.NotNull(vm.Runs);
        }
    }
}
