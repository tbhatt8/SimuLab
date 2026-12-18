#include "plate.hpp"
#include <gtest/gtest.h>
#include <numeric>
using namespace lab;
TEST(Grid, rejectsInvalid) {
  EXPECT_THROW(Plate(2, 0, .1), std::invalid_argument);
  EXPECT_THROW(Plate(7, 0, .251), std::invalid_argument);
  Plate p(5, 1, .1);
  EXPECT_THROW(p.advance(1, 0, {{5, 1, 0}}), std::invalid_argument);
  EXPECT_THROW(p.load({1}), std::invalid_argument);
}
TEST(Grid, stencil) {
  Plate p(5, 0, .25);
  p.advance(2, 0, {{2, 2, 4}});
  EXPECT_EQ(p.values()[7], 1);
  EXPECT_EQ(p.values()[12], 4);
  EXPECT_EQ(p.values()[2], 0);
}
TEST(Grid, conserves) {
  for (bool implicit : {true, false}) {
    Plate p(11, 0, implicit ? 1 : .2, true, implicit);
    p.advance(25, 30, {{0, 2, 1}});
    auto a = p.values();
    EXPECT_NEAR(std::accumulate(a.begin(), a.end(), 0.), 25, 1e-5);
  }
}
double error(int m, bool implicit) {
  Plate p(m + 1, 0, .125, false, implicit);
  auto a = p.values();
  double pi = acos(-1);
  for (int i = 0; i <= m; i++)
    for (int j = 0; j <= m; j++)
      a[i * (m + 1) + j] = sin(pi * i / m) * sin(pi * j / m);
  p.load(a);
  p.advance(m * m / 8, 0, {});
  return std::abs(p.values()[a.size() / 2] - exp(-2 * pi * pi / 64));
}
TEST(Accuracy, secondOrder) {
  for (bool b : {true, false}) {
    auto fine = error(32, b);
    EXPECT_LT(fine, .001);
    EXPECT_GT(error(16, b) / fine, 3.8);
  }
}
