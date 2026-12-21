cmake_minimum_required(VERSION 3.28.0)

find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(sensorbench_imu_stream)

target_sources(app PRIVATE src/main.c src/frame.c)
target_sources_ifdef(CONFIG_SENSORBENCH_QUEUED app PRIVATE src/frame_queue.c)
target_sources_ifdef(CONFIG_SENSORBENCH_CONTROL app PRIVATE src/control.c)
target_sources_ifdef(CONFIG_SENSORBENCH_BENCHMARK app PRIVATE src/benchmark.c)
