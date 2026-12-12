set(CMAKE_POSITION_INDEPENDENT_CODE ON)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
add_compile_options($<$<COMPILE_LANGUAGE:CXX>:-fno-rtti>)
find_package(cxx REQUIRED CONFIG)
add_subdirectory(external)
set(ZNN_PLUGIN_SUPPORT_SOURCES
    process/self.cpp
    process/maps.cpp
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
add_library(zn_plugin_support STATIC ${ZNN_PLUGIN_SUPPORT_SOURCES})
target_compile_options(zn_plugin_support PRIVATE -fexceptions -funwind-tables)
target_include_directories(zn_plugin_support PUBLIC ${CMAKE_CURRENT_SOURCE_DIR})
target_link_libraries(zn_plugin_support PUBLIC cxx::cxx)

set(ZNN_COMMON_RUNTIME_LIBS log dl zn_plugin_support c++abi unwind)

add_library(zn_plt_yukiplt SHARED
    hook/backend/yukiplt.cpp
    hook/plugin_bind.cpp
    "${ZNN_METADATA_DIR}/plt.cpp"
)
set_target_properties(zn_plt_yukiplt PROPERTIES
    OUTPUT_NAME "plt_yukiplt"
    LIBRARY_OUTPUT_DIRECTORY "${CMAKE_SOURCE_DIR}/dist/${ANDROID_ABI}"
)
set(version_script "${CMAKE_CURRENT_SOURCE_DIR}/hook/plt_plugin.map")
target_link_libraries(zn_plt_yukiplt PRIVATE yukiplt ${ZNN_COMMON_RUNTIME_LIBS})
target_link_options(zn_plt_yukiplt PRIVATE
    -Wl,-z,max-page-size=16384
    -Wl,-z,common-page-size=16384
    -Wl,--undefined=znn_plugin_metadata
    -Wl,-z,nodelete
    -Wl,--exclude-libs,ALL
    "-Wl,--version-script=${version_script}"
)
set_property(TARGET zn_plt_yukiplt APPEND PROPERTY LINK_DEPENDS "${version_script}")
target_compile_options(zn_plt_yukiplt PRIVATE -Wall -Wextra -fvisibility=hidden -fvisibility-inlines-hidden)
target_link_options(zn_plt_yukiplt PRIVATE -Wl,--eh-frame-hdr)
target_compile_options(zn_plt_yukiplt PRIVATE -fexceptions -funwind-tables)
if (CMAKE_STRIP)
    add_custom_command(TARGET zn_plt_yukiplt POST_BUILD
        COMMAND "${CMAKE_STRIP}" --strip-unneeded "$<TARGET_FILE:zn_plt_yukiplt>"
        VERBATIM)
endif ()

add_custom_target(plugins ALL DEPENDS zn_plt_yukiplt)
