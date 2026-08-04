#include "openmm/Context.h"
#include "openmm/Platform.h"
#include "openmm/System.h"
#include "openmm/VerletIntegrator.h"

#include <chrono>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>

using namespace OpenMM;

namespace {

void addParticles(System& system, int count) {
    for (int i = 0; i < count; ++i)
        system.addParticle(12.0);
}

void buildWorkload(System& system, const std::string& workload, int size) {
    if (size < 1)
        throw std::runtime_error("size must be positive");
    if (workload == "none") {
        addParticles(system, size);
        return;
    }
    if (workload == "chain") {
        addParticles(system, size);
        for (int i = 1; i < size; ++i)
            system.addConstraint(i-1, i, 0.1);
        return;
    }
    if (workload == "star") {
        addParticles(system, size+1);
        for (int i = 1; i <= size; ++i)
            system.addConstraint(0, i, 0.1);
        return;
    }
    if (workload == "hbond") {
        addParticles(system, size*4);
        for (int group = 0; group < size; ++group) {
            const int center = group*4;
            system.addConstraint(center, center+1, 0.1);
            system.addConstraint(center, center+2, 0.1);
            system.addConstraint(center, center+3, 0.1);
        }
        return;
    }
    if (workload == "water") {
        addParticles(system, size*3);
        for (int group = 0; group < size; ++group) {
            const int first = group*3;
            system.addConstraint(first, first+1, 0.1);
            system.addConstraint(first, first+2, 0.1);
            system.addConstraint(first+1, first+2, 0.15);
        }
        return;
    }
    if (workload == "unequal_triangle") {
        addParticles(system, size*3);
        for (int group = 0; group < size; ++group) {
            const int first = group*3;
            system.addConstraint(first, first+1, 0.1);
            system.addConstraint(first, first+2, 0.2);
            system.addConstraint(first+1, first+2, 0.223606798);
        }
        return;
    }
    if (workload == "hinge") {
        addParticles(system, size*4);
        for (int group = 0; group < size; ++group) {
            const int first = group*4;
            system.addConstraint(first, first+1, 0.1);
            system.addConstraint(first, first+2, 0.1);
            system.addConstraint(first+1, first+2, 0.1);
            system.addConstraint(first+1, first+3, 0.1);
            system.addConstraint(first+2, first+3, 0.1);
        }
        return;
    }
    throw std::runtime_error("unknown workload: "+workload);
}

} // namespace

int main(int argc, char** argv) {
    if (argc != 4) {
        std::cerr << "usage: context_creation WORKLOAD SIZE REPETITIONS\n";
        return 2;
    }
    try {
        const std::string workload(argv[1]);
        const int size = std::stoi(argv[2]);
        const int repetitions = std::stoi(argv[3]);
        System system;
        buildWorkload(system, workload, size);
        Platform& platform = Platform::getPlatformByName("Reference");

        std::cout << "{\"workload\":\"" << workload << "\",\"size\":" << size
                  << ",\"particles\":" << system.getNumParticles()
                  << ",\"constraints\":" << system.getNumConstraints() << ",\"samples_ms\":[";
        for (int repeat = 0; repeat < repetitions; ++repeat) {
            VerletIntegrator integrator(0.001);
            const auto started = std::chrono::steady_clock::now();
            {
                Context context(system, integrator, platform);
            }
            const auto stopped = std::chrono::steady_clock::now();
            const double elapsed =
                    std::chrono::duration<double, std::milli>(stopped-started).count();
            if (repeat != 0)
                std::cout << ',';
            std::cout << std::fixed << std::setprecision(6) << elapsed;
        }
        std::cout << "]}\n";
        return 0;
    }
    catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
