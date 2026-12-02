#pragma once

#include <cctype>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <vector>

using namespace std;

inline void (*terminarPorError)(int) = [](int codigo) { exit(codigo); };

inline vector<string> leerUrls(const string& ruta) {
    ifstream archivo(ruta);
    if (!archivo.is_open()) {
        cerr << "No se pudo abrir el listado de URLs: " << ruta << "\n";
        terminarPorError(1);
        return {};
    }
    vector<string> urls;
    string linea;
    while (getline(archivo, linea)) {
        size_t ini = linea.find_first_not_of(" \t\r\n");
        if (ini == string::npos) continue;
        size_t fin = linea.find_last_not_of(" \t\r\n");
        linea = linea.substr(ini, fin - ini + 1);
        if (linea[0] == '#') continue;
        urls.push_back(linea);
    }
    return urls;
}

inline string leerArchivo(const string& ruta) {
    ifstream archivo(ruta, ios::binary);
    if (!archivo.is_open()) {
        cerr << "No se pudo abrir el archivo: " << ruta << "\n";
        terminarPorError(1);
        return "";
    }
    stringstream ss;
    ss << archivo.rdbuf();
    return ss.str();
}

inline string obtenerTexto(const string& fuente, int indice) {
    string url = fuente;
    bool trae_esquema = fuente.rfind("http://", 0) == 0 || fuente.rfind("https://", 0) == 0;
    if (!trae_esquema) {
        ifstream local(fuente);
        if (local.good()) return leerArchivo(fuente);
        url = "https://" + fuente;
    }

    for (char c : url) {
        unsigned char u = (unsigned char)c;
        if (!(isalnum(u) || c == ':' || c == '/' || c == '.' || c == '-' || c == '_' || c == '~' ||
              c == '%' || c == '?' || c == '=' || c == '&')) {
            cerr << "URL con caracteres no permitidos: " << fuente << "\n";
            terminarPorError(1);
            return "";
        }
    }
    string temporal = "libro_" + to_string(indice) + ".txt";
    string orden = "curl -sSL --fail --max-time 120 -A \"bolsa-palabras-itam\" -o " + temporal +
                   " " + url;
    if (system(orden.c_str()) != 0) {
        cerr << "Fallo la descarga de " << url << "\n"
             << "Si fue un 503, Gutenberg bloqueo temporalmente esta IP: espera (ver Retry-After) "
             << "y mientras tanto prueba con rutas locales (data/urls_locales.txt).\n";
        terminarPorError(1);
        return "";
    }
    string texto = leerArchivo(temporal);
    remove(temporal.c_str());
    return texto;
}

inline void contarPalabrasEn(map<string, int>& conteo, const char* texto, size_t n) {
    string palabra;
    auto cerrar = [&]() {
        if (palabra.size() >= 2) conteo[palabra]++;
        palabra.clear();
    };
    for (size_t i = 0; i < n; i++) {
        unsigned char c = (unsigned char)texto[i];
        if (c < 128 && isalnum(c)) palabra += (char)tolower(c);
        else cerrar();
    }
    cerrar();
}

inline map<string, int> contarPalabras(const string& texto) {
    map<string, int> conteo;
    contarPalabrasEn(conteo, texto.data(), texto.size());
    return conteo;
}

inline vector<string> construirVocabulario(const vector<map<string, int>>& conteos) {
    set<string> unicas;
    for (const auto& c : conteos)
        for (const auto& par : c) unicas.insert(par.first);
    return vector<string>(unicas.begin(), unicas.end());
}

inline void escribirCsv(const string& ruta, const vector<string>& vocabulario,
                 const vector<map<string, int>>& conteos) {
    ofstream salida(ruta);
    if (!salida.is_open()) {
        cerr << "No se pudo crear el archivo de salida: " << ruta << "\n";
        terminarPorError(1);
        return;
    }
    for (size_t j = 0; j < vocabulario.size(); j++) {
        if (j > 0) salida << ",";
        salida << vocabulario[j];
    }
    salida << "\n";
    for (const auto& c : conteos) {
        for (size_t j = 0; j < vocabulario.size(); j++) {
            if (j > 0) salida << ",";
            auto it = c.find(vocabulario[j]);
            salida << (it == c.end() ? 0 : it->second);
        }
        salida << "\n";
    }
}
