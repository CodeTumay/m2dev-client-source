#include <wincrypt.h>
#pragma comment(lib, "Crypt32.lib")

static PyObject* TransformSavedAccount(PyObject* args, bool protect)
{
	char* data = nullptr;
	int size = 0;
	if (!PyArg_ParseTuple(args, "s#", &data, &size))
		return nullptr;

	DATA_BLOB input = { static_cast<DWORD>(size), reinterpret_cast<BYTE*>(data) };
	DATA_BLOB output = {};
	const BOOL succeeded = protect
		? CryptProtectData(&input, L"Metin2 Origins saved account", nullptr, nullptr, nullptr, CRYPTPROTECT_UI_FORBIDDEN, &output)
		: CryptUnprotectData(&input, nullptr, nullptr, nullptr, nullptr, CRYPTPROTECT_UI_FORBIDDEN, &output);
	if (!succeeded)
		Py_RETURN_NONE;

	PyObject* result = PyString_FromStringAndSize(reinterpret_cast<const char*>(output.pbData), output.cbData);
	SecureZeroMemory(output.pbData, output.cbData);
	LocalFree(output.pbData);
	return result;
}

static PyObject* appProtectSavedAccount(PyObject*, PyObject* args)
{
	return TransformSavedAccount(args, true);
}

static PyObject* appUnprotectSavedAccount(PyObject*, PyObject* args)
{
	return TransformSavedAccount(args, false);
}

static PyObject* appCommitSavedAccountCache(PyObject*, PyObject* args)
{
	const char* temporary = nullptr;
	if (!PyArg_ParseTuple(args, "s", &temporary))
		return nullptr;
	return PyBool_FromLong(MoveFileExA(temporary, "cache/credentials.json", MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH));
}
