#pragma once

#include "raylib.h"
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <string>
#include <vector>
#include <unordered_map>

#if defined(_WIN32)
extern "C" __declspec(dllimport) unsigned long __stdcall GetModuleFileNameA(void* hModule, char* lpFilename, unsigned long nSize);
#elif defined(__linux__)
#include <unistd.h>
#endif

// =============================================================================
// UltraPak: Self-Contained CPS-2 Asset Archive + Multi-Root Disk Resolver
// Ensures NazareneUltra.exe ALWAYS loads 100% of CPS-2 sprites, panoramas,
// HD tiles, portraits, maps, and QSound voices even if launched standalone
// from inside a .zip, from another folder, or from ultra/NazareneUltra.exe!
// =============================================================================
class UltraPak {
public:
    struct Entry {
        uint64_t offset;
        uint32_t size;
    };

    static void Init() {
        if (s_initialized) return;
        s_initialized = true;

        // 1. Discover self executable path to check for appended NUPK archive
        char exePath[1024] = { 0 };
#if defined(_WIN32)
        unsigned long len = GetModuleFileNameA(nullptr, exePath, sizeof(exePath) - 1);
        if (len > 0) exePath[len] = '\0';
#elif defined(__linux__)
        ssize_t len = readlink("/proc/self/exe", exePath, sizeof(exePath) - 1);
        if (len > 0) exePath[len] = '\0';
#endif
        if (exePath[0] != '\0') {
            if (TryMountPakFile(exePath)) {
                TraceLog(LOG_INFO, "ULTRAPAK: Mounted self-contained archive from executable (%d files)", (int)s_entries.size());
            }
        }

        // 2. Also check standalone pak files if not embedded
        if (s_entries.empty()) {
            const char* pakCandidates[] = {
                "assets_ultra.pak",
                "ultra/assets_ultra.pak",
                "../assets_ultra.pak",
                "../ultra/assets_ultra.pak"
            };
            for (const char* cand : pakCandidates) {
                if (TryMountPakFile(cand)) {
                    TraceLog(LOG_INFO, "ULTRAPAK: Mounted external %s (%d files)", cand, (int)s_entries.size());
                    break;
                }
            }
        }

        // 3. Discover disk root prefix as fallback/override (e.g. Anbernic RG-353V)
        const char* prefixes[] = { "", "ultra/", "../", "../ultra/", "../../" };
        for (const char* pre : prefixes) {
            std::string probe = std::string(pre) + "assets/ultra/portrait_jesus_ultra.png";
            if (FileExists(probe.c_str())) {
                s_diskPrefix = pre;
                break;
            }
        }
    }

    static void Close() {
        if (s_pakFile) {
            std::fclose(s_pakFile);
            s_pakFile = nullptr;
        }
        s_entries.clear();
        s_initialized = false;
    }

    static bool ReadBytes(const char* relPath, std::vector<unsigned char>& outData) {
        Init();
        std::string norm = NormalizeKey(relPath);

        // Prefer disk file if present alongside ultra/assets (easy modding & handhelds), else embedded pak!
        std::string diskPath = s_diskPrefix + norm;
        if (FileExists(diskPath.c_str())) {
            int dataSize = 0;
            unsigned char* raw = LoadFileData(diskPath.c_str(), &dataSize);
            if (raw && dataSize > 0) {
                outData.assign(raw, raw + dataSize);
                UnloadFileData(raw);
                return true;
            }
            if (raw) UnloadFileData(raw);
        }

        if (s_pakFile) {
            auto it = s_entries.find(norm);
            if (it != s_entries.end() && it->second.size > 0) {
                outData.resize(it->second.size);
#if defined(_WIN32)
                _fseeki64(s_pakFile, static_cast<long long>(it->second.offset), SEEK_SET);
#else
                std::fseek(s_pakFile, static_cast<long>(it->second.offset), SEEK_SET);
#endif
                size_t got = std::fread(outData.data(), 1, it->second.size, s_pakFile);
                if (got == it->second.size) return true;
            }
        }
        return false;
    }

    static Texture2D LoadTextureAsset(const char* relPath, int filter = TEXTURE_FILTER_BILINEAR) {
        std::vector<unsigned char> bytes;
        if (!ReadBytes(relPath, bytes)) return Texture2D{};
        const char* ext = GetFileExtension(relPath);
        if (!ext || ext[0] == '\0') ext = ".png";
        Image img = LoadImageFromMemory(ext, bytes.data(), static_cast<int>(bytes.size()));
        if (img.data == nullptr) return Texture2D{};
        Texture2D tex = LoadTextureFromImage(img);
        UnloadImage(img);
        if (tex.id > 0) {
            SetTextureFilter(tex, filter);
        }
        return tex;
    }

    static Wave LoadWaveAsset(const char* relPath) {
        std::vector<unsigned char> bytes;
        if (!ReadBytes(relPath, bytes)) return Wave{};
        const char* ext = GetFileExtension(relPath);
        if (!ext || ext[0] == '\0') ext = ".wav";
        return LoadWaveFromMemory(ext, bytes.data(), static_cast<int>(bytes.size()));
    }

private:
    static inline bool s_initialized = false;
    static inline FILE* s_pakFile = nullptr;
    static inline std::unordered_map<std::string, Entry> s_entries;
    static inline std::string s_diskPrefix;

    static std::string NormalizeKey(const char* path) {
        std::string s(path ? path : "");
        for (char& c : s) {
            if (c == '\\') c = '/';
        }
        while (s.rfind("./", 0) == 0) s.erase(0, 2);
        return s;
    }

    static bool TryMountPakFile(const char* filepath) {
        FILE* fp = std::fopen(filepath, "rb");
        if (!fp) return false;

#if defined(_WIN32)
        if (_fseeki64(fp, 0, SEEK_END) != 0) { std::fclose(fp); return false; }
        long long fileLen = _ftelli64(fp);
#else
        if (std::fseek(fp, 0, SEEK_END) != 0) { std::fclose(fp); return false; }
        long long fileLen = std::ftell(fp);
#endif
        if (fileLen < 20) {
            std::fclose(fp);
            return false;
        }

        // Footer (16 bytes): [uint64_t pakStartOffset][uint32_t fileCount][char magic[4] = "NUPK"]
#if defined(_WIN32)
        _fseeki64(fp, fileLen - 16, SEEK_SET);
#else
        std::fseek(fp, static_cast<long>(fileLen - 16), SEEK_SET);
#endif
        uint64_t pakStart = 0;
        uint32_t fileCount = 0;
        char magic[4] = { 0 };
        if (std::fread(&pakStart, 8, 1, fp) != 1 ||
            std::fread(&fileCount, 4, 1, fp) != 1 ||
            std::fread(magic, 1, 4, fp) != 4) {
            std::fclose(fp);
            return false;
        }

        if (std::memcmp(magic, "NUPK", 4) != 0 || pakStart >= static_cast<uint64_t>(fileLen - 16) || fileCount > 5000) {
            std::fclose(fp);
            return false;
        }

#if defined(_WIN32)
        _fseeki64(fp, static_cast<long long>(pakStart), SEEK_SET);
#else
        std::fseek(fp, static_cast<long>(pakStart), SEEK_SET);
#endif

        s_entries.clear();
        for (uint32_t i = 0; i < fileCount; ++i) {
            uint32_t pathLen = 0;
            if (std::fread(&pathLen, 4, 1, fp) != 1 || pathLen == 0 || pathLen > 512) {
                s_entries.clear();
                std::fclose(fp);
                return false;
            }
            std::string key(pathLen, '\0');
            if (std::fread(&key[0], 1, pathLen, fp) != pathLen) {
                s_entries.clear();
                std::fclose(fp);
                return false;
            }
            uint32_t dataLen = 0;
            if (std::fread(&dataLen, 4, 1, fp) != 1) {
                s_entries.clear();
                std::fclose(fp);
                return false;
            }
#if defined(_WIN32)
            uint64_t dataOffset = static_cast<uint64_t>(_ftelli64(fp));
            _fseeki64(fp, static_cast<long long>(dataOffset + dataLen), SEEK_SET);
#else
            uint64_t dataOffset = static_cast<uint64_t>(std::ftell(fp));
            std::fseek(fp, static_cast<long>(dataOffset + dataLen), SEEK_SET);
#endif
            s_entries[NormalizeKey(key.c_str())] = Entry{ dataOffset, dataLen };
        }

        s_pakFile = fp;
        return !s_entries.empty();
    }
};
