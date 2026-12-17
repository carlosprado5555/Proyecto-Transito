#include <cstdlib>
#include <omp.h>
#include <queue>
#include <vector>

using namespace std;

struct NodoHeap{
    int f;
    int i;
    bool operator>(const NodoHeap& x) const{
        return f > x.f;
    }
};

int sentido(int i, int n){
    if(i == 0 || i == n || i%2 == 0){
        return 0;
    }
    return (i%4 == 1) ? 1 : -1;
}

bool permitido(int r1, int c1, int r2, int c2, int n){
    int dr= r2-r1;
    int dc = c2-c1;
    if (dr==0){
        int s = sentido(r1, n);
        return (s==0 || s==dc);
    }
    else{
        int s = sentido(c1, n);
        return (s==0 || s==dr);
    }
}

int astar(int n, int sr, int sc, int gr, int gc, int* coordenadas_salida){
    const int columnas = n+1;
    const int total = columnas*columnas;
    const int inicio = sr * columnas + sc;
    const int meta = gr * columnas + gc;

    if (inicio == meta){
        coordenadas_salida[0]=sr;
        coordenadas_salida[1]=sc;
        return 1;
    }
    int inf_costo = 1'000'000'000;
    vector<int> g(total, inf_costo);
    vector<int> padre(total, -1);
    vector<unsigned char> cerrado(total, 0);
    priority_queue<NodoHeap, vector<NodoHeap>, greater<NodoHeap>> heap;
    const int h0 = abs(sr-gr) + abs(sc-gc);
    g[inicio] = 0;
    heap.push({h0, inicio});

    int dr[4] = {-1, 1, 0, 0};
    int dc[4] = {0, 0, -1, 1};
    bool encontrado = false;

    while(!heap.empty()){
        NodoHeap actual = heap.top();
        heap.pop();
        const int act = actual.i;
        if(cerrado[act]){
            continue;
        }
        if(act==meta){
            encontrado=true;
            break;
        }
        cerrado[act]=1;

        const int r =act/columnas;
        const int c=act%columnas;
        for(int d=0; d<4; d++){
            int nr = r+dr[d];
            int nc = c+dc[d];
            if(nr<0 || nr>n ||nc<0 || nc>n){continue;}
            if(!permitido(r, c, nr, nc, n)){continue;}
            int n_i = nr*columnas+nc;
            if(cerrado[n_i]){continue;}

            int tentativo = g[act]+1;
            if(tentativo<g[n_i]){
                padre[n_i] = act;
                g[n_i]= tentativo;
                int h = abs(nr-gr)+abs(nc-gc);
                heap.push({tentativo + h, n_i});
            }
        }
    }
    if(!encontrado){return 0;}
    vector<int> camino_invertido;
    camino_invertido.reserve(total);
    int curr = meta;
    while(curr != -1){
        camino_invertido.push_back(curr);
        if(curr==inicio){break;}
        curr=padre[curr];
    }

    const int largo = static_cast<int>(camino_invertido.size());
    for(int k=0; k<largo; ++k){
        int nodo = camino_invertido[largo-1-k];
        coordenadas_salida[2*k] = nodo / columnas;
        coordenadas_salida[2*k + 1] = nodo % columnas;
    }
    return largo;
}

#if defined(_WIN32)
    #define RUTAS_API extern "C" __declspec(dllexport)
#else
    #define RUTAS_API extern "C"
#endif

RUTAS_API void calcular_rutas_omp(int n, int num_veh, const int* inicio_r, const int* inicio_c, const int* destino_r, const int* destino_c, int*longitudes, int* rutas){
    const int max_nodos = (n+1)*(n+1);
    #pragma omp parallel for schedule(dynamic)
    for(int i=0; i<num_veh; i++){
        int* destino_veh = rutas +(i * max_nodos *2);
        longitudes[i] = astar(n, inicio_r[i], inicio_c[i], destino_r[i], destino_c[i], destino_veh);
    }
}