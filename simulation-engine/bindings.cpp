#include "plate.hpp"
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
namespace py = pybind11;
PYBIND11_MODULE(thermal, m) {
  py::class_<lab::Source>(m, "Source").def(py::init<int, int, double>());
  py::class_<lab::Plate>(m, "Plate")
      .def(py::init<int, double, double, bool, bool>())
      .def("load", &lab::Plate::load)
      .def("values", &lab::Plate::values)
      .def("advance", &lab::Plate::advance,
           py::call_guard<py::gil_scoped_release>());
}
