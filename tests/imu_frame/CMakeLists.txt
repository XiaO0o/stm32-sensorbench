cmake_minimum_required(VERSION 3.28.0)
find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(sensorbench_frame_test)

set(encoder_dir ${CMAKE_CURRENT_SOURCE_DIR}/../../firmware/imu_stream/src)
target_sources(app PRIVATE src/main.c src/queue.c src/control_test.c
  src/benchmark_test.c ${encoder_dir}/benchmark.c
  ${encoder_dir}/frame.c ${encoder_dir}/frame_queue.c ${encoder_dir}/control.c)
target_compile_definitions(app PRIVATE CONFIG_SENSORBENCH_BENCHMARK=1 CONFIG_SENSORBENCH_STABILITY=1)
target_include_directories(app PRIVATE ${encoder_dir} ${CMAKE_CURRENT_BINARY_DIR})
generate_inc_file_for_target(app
  ${CMAKE_CURRENT_SOURCE_DIR}/../fixtures/uart_v1/valid.bin
  ${CMAKE_CURRENT_BINARY_DIR}/golden.inc)
