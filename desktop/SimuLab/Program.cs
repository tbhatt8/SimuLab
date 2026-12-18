using Avalonia;
using Avalonia.Controls;
using Avalonia.Controls.ApplicationLifetimes;
using Avalonia.Markup.Xaml;
using Avalonia.Media;
using Avalonia.Threading;
using Avalonia.Themes.Fluent;
namespace SimuLab;
class Program : Application
{
    [STAThread]
    public static void Main(string[] args) =>
        AppBuilder.Configure<Program>().UsePlatformDetect().StartWithClassicDesktopLifetime(args);
    public override void Initialize()
    {
        Styles.Add(new FluentTheme());
        RequestedThemeVariant = Avalonia.Styling.ThemeVariant.Dark;
    }
    public override void OnFrameworkInitializationCompleted()
    {
        if (ApplicationLifetime is IClassicDesktopStyleApplicationLifetime desktop)
        {
            var client = new HttpClient { Timeout = TimeSpan.FromSeconds(5) };
            var vm = new ConsoleViewModel(new Api(client));
            desktop.MainWindow = new MainWindow { DataContext = vm };
            var timer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(1) };
            timer.Tick += (_, _) =>
            {
                if (vm.RefreshCommand.CanExecute(null))
                    vm.RefreshCommand.Execute(null);
            };
            desktop.Exit += (_, _) =>
            {
                timer.Stop();
                client.Dispose();
            };
            timer.Start();
        }
        base.OnFrameworkInitializationCompleted();
    }
}
public partial class MainWindow : Window
{
    public MainWindow() => AvaloniaXamlLoader.Load(this);
}
public class Trace : Control
{
    public static readonly StyledProperty<double[]> DataProperty =
        AvaloniaProperty.Register<Trace, double[]>(nameof(Data), []);
    public double[] Data
    {
        get => GetValue(DataProperty);
        set => SetValue(DataProperty, value);
    }
    public bool Map { get; set; }
    static Trace() => AffectsRender<Trace>(DataProperty);
    public override void Render(DrawingContext ctx)
    {
        var a = Data;
        if (a.Length == 0)
            return;
        double low = a.Min(), range = Math.Max(a.Max() - low, 1e-7);
        int n = (int)Math.Sqrt(a.Length);
        double w = Bounds.Width, h = Bounds.Height, side = Math.Min(w, h) / n;
        Point P(int i) => new(i * w / Math.Max(1, a.Length - 1), h * (1 - (a[i] - low) / range));
        var pen = new Pen(Brushes.Turquoise, 2);
        for (int i = 0; i < a.Length; i++)
        {
            if (Map)
            {
                var t = (byte)(255 * (a[i] - low) / range);
                ctx.FillRectangle(new SolidColorBrush(Color.FromRgb(t, 90, (byte)(255 - t))),
                                  new Rect(i % n * side, i / n * side, side + .3, side + .3));
            }
            else if (i > 0)
                ctx.DrawLine(pen, P(i - 1), P(i));
        }
    }
}
