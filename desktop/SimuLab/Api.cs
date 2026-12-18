using System.Net.Http.Json;
using System.Text.Json;
namespace SimuLab;
public record Policy(bool Connected, string Fault, double Hz, double Offset, int Delay, double Noise);
public record Instrument(string Name, string State, string Unit, Policy Config);
public record Diagnostic(string Severity, string Reason, int Health);
public record Sample(double Ts, double? Value, Diagnostic Result);
public record Run(int Id, string Status, int Step, double Peak);
public record Snapshot(Instrument[] Devices, Dictionary<string, Sample> Latest, Run? Run);
public record Field(double[] Grid);
public class Api(HttpClient client)
{
    public async Task<T> Request<T>(string address, string path, object? body = null, bool put = false)
    {
        var uri = new Uri(new Uri(address.TrimEnd('/') + "/"), "api/v1/" + path);
        using var request = new HttpRequestMessage(body == null ? HttpMethod.Get
                                                   : put        ? HttpMethod.Put
                                                                : HttpMethod.Post,
                                                   uri);
        if (body != null)
            request.Content = JsonContent.Create(body);
        using var response = await client.SendAsync(request);
        if (!response.IsSuccessStatusCode)
            throw new HttpRequestException($"{response.StatusCode}: {await response.Content.ReadAsStringAsync()}");
        return await response.Content.ReadFromJsonAsync<T>() ?? throw new JsonException("Empty response");
    }
}
