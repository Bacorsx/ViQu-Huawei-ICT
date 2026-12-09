# Compilación del firmware del nodo para PC (simulación con sensores simulados).
# El mismo código se compila para el T-Beam con PlatformIO (platformio.ini).
#
#   cmake -S firmware -B firmware/build && cmake --build firmware/build -j
cmake_minimum_required(VERSION 3.15)
project(edgeiot_nodo LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release)
endif()
# GCC 15 ya no incluye <cstdint> de forma indirecta y microReticulum (fijado más abajo) usa
# uint8_t sin incluirlo: se fuerza el include en todo el C++ en vez de parchar la biblioteca.
if(NOT MSVC)
    add_compile_options($<$<COMPILE_LANGUAGE:CXX>:-include$<SEMICOLON>cstdint>)
endif()

# microReticulum (port C++ de Reticulum), fijado a la versión probada
set(RNS_BUILD_TESTS OFF CACHE BOOL "" FORCE)
set(RNS_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
set(RNS_BUILD_INTEROP OFF CACHE BOOL "" FORCE)
set(RNS_USE_PROVISIONING OFF CACHE BOOL "" FORCE)
set(MICRORETICULUM_DIR "" CACHE PATH "Copia local de microReticulum (opcional)")

include(FetchContent)
# Parche: inicia los almacenes de rutas y destinos conocidos también en nodos extremos
# (sin transporte). Se aplica una sola vez (idempotente).
set(PARCHE "${CMAKE_CURRENT_SOURCE_DIR}/parches/microreticulum_almacenes_nodo_extremo.patch")
set(APLICAR_PARCHE sh -c "git apply --reverse --check ${PARCHE} 2>/dev/null || git apply ${PARCHE}")
if(MICRORETICULUM_DIR AND IS_DIRECTORY "${MICRORETICULUM_DIR}")
    execute_process(COMMAND ${APLICAR_PARCHE} WORKING_DIRECTORY "${MICRORETICULUM_DIR}")
    FetchContent_Declare(microreticulum SOURCE_DIR "${MICRORETICULUM_DIR}")
else()
    FetchContent_Declare(microreticulum
        GIT_REPOSITORY https://github.com/attermann/microReticulum.git
        GIT_TAG 40fa628809d57140180c1c833559ab96fec992c1
        PATCH_COMMAND ${APLICAR_PARCHE})
endif()
FetchContent_MakeAvailable(microreticulum)

add_executable(nodo_sim
    src/main_native.cpp
    src/NodoApp.cpp
    lib/telemetria/Telemetria.cpp
    lib/sensores/Sensores.cpp
    lib/hal_sim/HalSim.cpp
    lib/radio_virtual/LoRaVirtualInterface.cpp
)
target_include_directories(nodo_sim PRIVATE src lib)
target_link_libraries(nodo_sim PRIVATE microReticulum)
target_compile_options(nodo_sim PRIVATE -Wall -Wno-unused-parameter)

# Prueba de la especificación de la trama frente a la implementación Python
add_executable(prueba_telemetria pruebas/prueba_telemetria.cpp lib/telemetria/Telemetria.cpp)
target_include_directories(prueba_telemetria PRIVATE lib)
target_link_libraries(prueba_telemetria PRIVATE microReticulum)

add_executable(prueba_sensores pruebas/prueba_sensores.cpp lib/sensores/Sensores.cpp)
target_include_directories(prueba_sensores PRIVATE lib)
