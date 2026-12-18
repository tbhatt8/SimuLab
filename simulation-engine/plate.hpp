#pragma once
#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <vector>
namespace lab {
struct Source {
  int x, y;
  double rate;
};
class Plate {
  const int n;
  const double r;
  const bool insulated, implicit;
  std::vector<double> field, next, base;
  static int size(int width) {
    if (width < 3 || width > 1024)
      throw std::invalid_argument("Grid must be 3..1024");
    return width * width;
  }
  void edges(std::vector<double> &a, double wall) const {
    if (insulated)
      return;
    for (int i = 0; i < n; i++)
      a[i] = a[n * (n - 1) + i] = a[i * n] = a[i * n + n - 1] = wall;
  }

public:
  Plate(int width, double initial, double ratio, bool sealed = false,
        bool backward = false)
      : n(width), r(ratio), insulated(sealed), implicit(backward),
        field(size(width), initial), next(field), base(field) {
    if (!std::isfinite(initial) || !std::isfinite(r) || r <= 0 ||
        r > (implicit ? 2 : .25))
      throw std::invalid_argument("Invalid initial state or diffusion number");
  }
  const auto &values() const { return field; }
  void load(const std::vector<double> &a) {
    if (a.size() != field.size() ||
        !std::all_of(a.begin(), a.end(),
                     [](double v) { return std::isfinite(v); }))
      throw std::invalid_argument("Invalid field");
    field = a;
  }
  // Source strengths are temperature increments per step.
  void advance(int steps, double wall, const std::vector<Source> &sources) {
    if (steps < 0 || steps > 100000 || !std::isfinite(wall))
      throw std::invalid_argument("Invalid step or wall");
    for (auto s : sources)
      if (s.x < 0 || s.y < 0 || s.x >= n || s.y >= n || !std::isfinite(s.rate))
        throw std::invalid_argument("Invalid source");
    edges(field, wall);
    edges(next, wall);
    for (int t = 0; t < steps; t++) {
      base = field;
      for (auto s : sources)
        base[s.y * n + s.x] += s.rate;
      // Backward Euler solves (I-rL)u = base by Jacobi iteration.
      for (int k = 0;; k++) {
        double delta = 0;
        int b = insulated ? 0 : 1;
        for (int y = b; y < n - b; y++)
          for (int x = b; x < n - b; x++) {
            int i = y * n + x;
            double sum = field[x ? i - 1 : i] + field[x < n - 1 ? i + 1 : i] +
                         field[y ? i - n : i] + field[y < n - 1 ? i + n : i];
            next[i] = implicit ? (base[i] + r * sum) / (1 + 4 * r)
                               : base[i] + r * (sum - 4 * field[i]);
            if (implicit)
              delta = std::max(delta, std::abs(next[i] - field[i]));
          }
        field.swap(next);
        if (!implicit || delta < 1e-11)
          break;
        if (k >= 300)
          throw std::runtime_error("Jacobi failed to converge");
      }
    }
  }
};
} // namespace lab
