/* Pobieranie pakietu przez systemowe WinHTTP i weryfikacja SHA-256 przez CNG.
 * Instalator uruchamia program w prywatnym katalogu tymczasowym NSIS. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <winhttp.h>
#include <bcrypt.h>
#include "wydanie.h"

static BYTE buffer[65536];
static const BYTE expected[32] = ORION_SHA256;
static const WCHAR file[] = L"pakiet.exe";

static UINT download(void) {
    UINT result = 1;
    HANDLE output = INVALID_HANDLE_VALUE;
    BCRYPT_ALG_HANDLE alg = NULL;
    BCRYPT_HASH_HANDLE hash = NULL;
    HINTERNET session = NULL, server = NULL, request = NULL;
    BYTE digest[32];
    DWORD status = 0, size = sizeof(status), n, written, total = 0;
    DWORD redirects = WINHTTP_OPTION_REDIRECT_POLICY_DISALLOW_HTTPS_TO_HTTP;

    session = WinHttpOpen(L"Artemis-II-Orion", WINHTTP_ACCESS_TYPE_DEFAULT_PROXY,
                          WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
    if (!session || !WinHttpSetTimeouts(session, 15000, 20000, 30000, 60000)) goto done;
    server = WinHttpConnect(session, L"github.com", INTERNET_DEFAULT_HTTPS_PORT, 0);
    if (!server) goto done;
    request = WinHttpOpenRequest(server, L"GET", ORION_PATH, NULL,
                                 WINHTTP_NO_REFERER, WINHTTP_DEFAULT_ACCEPT_TYPES,
                                 WINHTTP_FLAG_SECURE);
    if (!request ||
        !WinHttpSetOption(request, WINHTTP_OPTION_REDIRECT_POLICY, &redirects, sizeof(redirects)) ||
        !WinHttpSendRequest(request, WINHTTP_NO_ADDITIONAL_HEADERS, 0, NULL, 0, 0, 0) ||
        !WinHttpReceiveResponse(request, NULL) ||
        !WinHttpQueryHeaders(request, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER,
                             NULL, &status, &size, NULL) || status != 200) goto done;
    result = 2;
    if (BCryptOpenAlgorithmProvider(&alg, BCRYPT_SHA256_ALGORITHM, NULL, 0) ||
        BCryptCreateHash(alg, &hash, NULL, 0, NULL, 0, 0)) goto done;
    output = CreateFileW(file, GENERIC_WRITE, 0, NULL, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, NULL);
    if (output == INVALID_HANDLE_VALUE) goto done;
    for (;;) {
        result = 1;
        if (!WinHttpReadData(request, buffer, sizeof(buffer), &n)) goto done;
        if (!n) break;
        result = 3;
        if (n > ORION_SIZE - total) goto done;
        total += n;
        result = 2;
        if (BCryptHashData(hash, buffer, n, 0) ||
            !WriteFile(output, buffer, n, &written, NULL) || written != n) goto done;
    }
    result = 3;
    if (total != ORION_SIZE || BCryptFinishHash(hash, digest, sizeof(digest), 0)) goto done;
    for (unsigned i = 0; i < sizeof(digest); i++) {
        if (digest[i] != expected[i]) goto done;
    }
    result = 0;

done:
    if (output != INVALID_HANDLE_VALUE) {
        if (!CloseHandle(output)) result = 2;
        if (result) DeleteFileW(file);
    }
    if (hash) BCryptDestroyHash(hash);
    if (alg) BCryptCloseAlgorithmProvider(alg, 0);
    if (request) WinHttpCloseHandle(request);
    if (server) WinHttpCloseHandle(server);
    if (session) WinHttpCloseHandle(session);
    return result;
}

void start(void) {
    ExitProcess(download());
}
