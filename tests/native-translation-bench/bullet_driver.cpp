// Copyright (C) 2026 The Android Open Source Project
// SPDX-License-Identifier: Apache-2.0
// Adapter invoking upstream Bullet's demo classes with a fixed frame count.
#include "BenchmarkDemo.h"
#include "btBulletDynamicsCommon.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

extern bool gDisableDeactivation;

int main(int argc, char **argv) {
    if (argc != 3) return 2;
    int scene = atoi(argv[1]), frames = atoi(argv[2]);
    if (scene < 1 || scene > 7 || frames < 1 || frames > 1000) return 2;
    // Upstream demos use rand(); reseed to keep repeated runs identical.
    srand(1);
    gDisableDeactivation = true;
    BenchmarkDemo demo(scene);
    demo.initPhysics();
    for (int i = 0; i < frames; ++i) demo.clientMoveAndDisplay();
    btDynamicsWorld *world = demo.getDynamicsWorld();
    double checksum = 0;
    for (int i = 0; i < world->getNumCollisionObjects(); ++i) {
        const btTransform &t = world->getCollisionObjectArray()[i]->getWorldTransform();
        for (int j = 0; j < 3; ++j) {
            checksum += double(t.getOrigin()[j]) * (1 + (i + j) % 7);
            for (int k = 0; k < 3; ++k) checksum += double(t.getBasis()[j][k]);
        }
    }
    if (!isfinite(checksum)) return 3;
    printf("CHECK bullet-%d %.17g %d\n", scene, checksum, world->getNumCollisionObjects());
    return 0;
}
