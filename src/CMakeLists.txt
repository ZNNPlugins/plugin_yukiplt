cmake_minimum_required(VERSION 3.22.1)
project(znn_hook_plugin LANGUAGES C CXX)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)
if (ANDROID_ABI STREQUAL "armeabi")
    set(ZNN_LEGACY ON)
    set(CMAKE_CXX_STANDARD 14)
    add_compile_options($<$<COMPILE_LANGUAGE:CXX>:-Wno-c++1z-extensions>)
else ()
    set(ZNN_LEGACY OFF)
    set(CMAKE_CXX_STANDARD 20)
endif ()
set(CMAKE_CXX_STANDARD_REQUIRED ON)
add_compile_options($<$<COMPILE_LANGUAGE:CXX>:-fno-rtti>)
if (NOT ZNN_LEGACY)
    find_package(cxx REQUIRED CONFIG)
endif ()
add_subdirectory(external)
set(ZNN_PLUGIN_SUPPORT_SOURCES
    process/self.cpp
    process/maps.cpp
    process/dup_maps.cpp
    process/bti.cpp
    process/code_patch.cpp
    process/code_protect.cpp
    process/code_write.cpp
    process/mem_query.cpp
    process/got_patch.cpp
    hook/plt_elf_maps.cpp
    hook/plt_elf_scan.cpp
    hook/plt_elf_aps2.cpp
)
if (ZNN_LEGACY)
    list(APPEND ZNN_PLUGIN_SUPPORT_SOURCES utils/legacy_compat.cpp)
endif ()
add_library(zn_plugin_support STATIC ${ZNN_PLUGIN_SUPPORT_SOURCES})
set_target_properties(zn_plugin_support PROPERTIES POSITION_INDEPENDENT_CODE ON)
target_compile_options(zn_plugin_support PRIVATE -fexceptions -funwind-tables)
target_include_directories(zn_plugin_support PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}
    ${CMAKE_CURRENT_SOURCE_DIR}/include
)
if (TARGET cxx::cxx)
    target_link_libraries(zn_plugin_support PUBLIC cxx::cxx)
endif ()

set(ZNN_COMMON_RUNTIME_LIBS log dl zn_plugin_support)
if (NOT ZNN_LEGACY)
    list(APPEND ZNN_COMMON_RUNTIME_LIBS c++abi unwind)
endif ()
set(ZNN_BACKENDS_OUT_DIR "${CMAKE_BINARY_DIR}/out")
function(znn_add_backend_plugin kind target_suffix engine_name source_file)
    cmake_parse_arguments(ARG "EXCEPTIONS" "" "SOURCES;LIBS;INCLUDES;DEPS" ${ARGN})
    set(target_name "zn_${kind}_${target_suffix}")
    add_library(${target_name} SHARED ${source_file} hook/plugin_bind.cpp "${ZNN_METADATA_DIR}/${kind}.cpp" ${ARG_SOURCES})
    set_target_properties(${target_name} PROPERTIES
        OUTPUT_NAME "${kind}_${engine_name}"
        LIBRARY_OUTPUT_DIRECTORY "${CMAKE_SOURCE_DIR}/dist/${ANDROID_ABI}"
    )
    target_compile_definitions(${target_name} PRIVATE ZNN_ANDROID_ABI="${ANDROID_ABI}")
    if (kind STREQUAL "inline")
        target_compile_definitions(${target_name} PRIVATE ZNN_BUILD_INLINE_PLUGIN=1)
        set(version_script "${CMAKE_CURRENT_SOURCE_DIR}/hook/inline_plugin.map")
    else ()
        target_compile_definitions(${target_name} PRIVATE ZNN_BUILD_PLT_PLUGIN=1)
        set(version_script "${CMAKE_CURRENT_SOURCE_DIR}/hook/plt_plugin.map")
    endif ()
    target_include_directories(${target_name} PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}
        ${CMAKE_CURRENT_SOURCE_DIR}/include
        ${ARG_INCLUDES}
    )
    target_link_libraries(${target_name} PRIVATE ${ARG_LIBS} ${ZNN_COMMON_RUNTIME_LIBS})
    if (ARG_DEPS)
        add_dependencies(${target_name} ${ARG_DEPS})
    endif ()
    if (NOT (ANDROID_ABI STREQUAL "mips" OR ANDROID_ABI STREQUAL "mips64"))
        target_link_options(${target_name} PRIVATE
            -Wl,-z,max-page-size=16384
            -Wl,-z,common-page-size=16384
        )
    endif ()
    target_link_options(${target_name} PRIVATE
        -Wl,--undefined=znn_plugin_metadata
        -Wl,-z,nodelete
        -Wl,--exclude-libs,ALL
        "-Wl,--version-script=${version_script}"
    )
    set_property(TARGET ${target_name} APPEND PROPERTY LINK_DEPENDS "${version_script}")
    target_compile_options(${target_name} PRIVATE -Wall -Wextra -fvisibility=hidden -fvisibility-inlines-hidden)
    if (NOT ZNN_LEGACY)
        # All non-legacy plugins link zn_plugin_support (-fexceptions) and
        # unwind across dlopenFd boundaries via LLVM libunwind PT_GNU_EH_FRAME.
        target_compile_options(${target_name} PRIVATE -funwind-tables)
        target_link_options(${target_name} PRIVATE -Wl,--eh-frame-hdr)
    endif ()
    if (ARG_EXCEPTIONS)
        target_compile_options(${target_name} PRIVATE -fexceptions -funwind-tables)
    endif ()
    if (CMAKE_STRIP)
        add_custom_command(TARGET ${target_name} POST_BUILD
            COMMAND "${CMAKE_STRIP}" --strip-unneeded "$<TARGET_FILE:${target_name}>"
            VERBATIM)
    endif ()
    set(ZNN_PLUGIN_TARGETS ${ZNN_PLUGIN_TARGETS} ${target_name} PARENT_SCOPE)
endfunction()

znn_add_backend_plugin(plt yukiplt yukiplt hook/backend/yukiplt.cpp
    LIBS yukiplt
    EXCEPTIONS)

add_custom_target(plugins ALL DEPENDS ${ZNN_PLUGIN_TARGETS})
