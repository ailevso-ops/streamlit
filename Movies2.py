import streamlit as st
import pandas as pd
from google.cloud import firestore
from google.oauth2 import service_account
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError


def obtener_cliente_firestore():
    """Crear un cliente de Firestore con las credenciales de Streamlit."""
    info = dict(st.secrets["firebase"])
    credenciales = service_account.Credentials.from_service_account_info(info)
    return firestore.Client(project=info["project_id"], credentials=credenciales)

@st.cache_data(ttl=300)
def cargar_movies():
# Inicializar el cliente de Firestore con las credenciales de secrets.toml
    db = obtener_cliente_firestore()
   
#Leer todos los documentos de la colección "movies" y almacenarlos en un DataFrame
    documentos = db.collection("movies").stream()

#Convertir cada doc en un diccionario
    peliculas = [doc.to_dict() for doc in documentos]
    df = pd.DataFrame(peliculas)
    return df
#8.Formulario agregar nueva pelicula
def agregar_pelicula(name, genre, director, company):
    db = obtener_cliente_firestore()
    
    pelicula={
        "name": name,
        "genre": genre,
        "director": director,
        "company": company
    }
    db.collection("movies").document(name).create(pelicula)

st.sidebar.header("Nuevo Filme")
with st.sidebar.form('Formulario nuevo filme'):
    name = st.text_input("Nombre de la película")
    genre = st.text_input("Género")
    director = st.text_input("Director")
    company = st.text_input("Compañía productora")

    crear = st.form_submit_button('Agregar película')
if crear:
    name=name.strip()
    genre=genre.strip()
    director=director.strip()
    company=company.strip()

    if not name or not genre or not director or not company:
        st.sidebar.warning("Por favor, complete todos los campos")
    else:
        try:
            agregar_pelicula(name, genre, director, company)
            st.sidebar.success("Película agregada correctamente")
        except Exception:
            st.sidebar.error("Error al agregar la película")
        else:
            cargar_movies.clear()  # Limpiar la caché para que se recargue la lista de películas
            st.session_state['agregar_pelicula'] = True  # Indicar que se ha agregado una película para recargar la lista
            st.rerun()

if st.session_state.pop('agregar_pelicula', False):
    st.sidebar.success("Película agregada correctamente. La lista de películas se ha recargado.")
df_movies = cargar_movies()
#----------
st.header("Películas")
st.sidebar.header("Opciones")

mostrar_todas = st.sidebar.checkbox(
    "Mostrar todas las películas", 
    value=False)

if mostrar_todas:
    st.subheader("Todas las películas")
    st.dataframe(
        df_movies[['name', 'genre', 'director', 'company']])
    
#Busqueda por titulo
st.sidebar.subheader("Buscar película por título")
titulo_busqueda = st.sidebar.text_input("Escribe una parte del título")
buscar=st.sidebar.button("Buscar")

if buscar:
    titulo=titulo_busqueda.strip()
    if not titulo:
        st.sidebar.warning("Por favor, ingresa un título para buscar")
    else:
        df_filtrado = df_movies[df_movies['name'].str.contains(titulo, case=False, regex=False, na=False)]
        if df_filtrado.empty:
            st.warning(f"No se encontraron películas con el título que contiene '{titulo}'")
        else:
            st.subheader(f"Resultados de búsqueda para '{titulo}'")
            st.dataframe(df_filtrado[['name', 'genre', 'director', 'company']])

#7.Busqueda por Director
def filtrar_por_director(df, director):
    return df[df['director'] == director]

#agregando widget de seleccion de director
directores = df_movies['director'].dropna().unique()
st.sidebar.subheader("Filtrar por director")
director_seleccionado = st.sidebar.selectbox("Selecciona un director", options=directores)

buscar_director = st.sidebar.button("Buscar peliculas del director")
if buscar_director:
    filmes_director = filtrar_por_director(df_movies, director_seleccionado)
    st.subheader(f"Películas dirigidas por {director_seleccionado}")
    st.write(f"Total de películas encontradas: {len(filmes_director)}")

    st.dataframe(filmes_director[['name', 'genre', 'director', 'company']])

#Libro de Visitas Postgresql
#Conexion a la base de datos PostgreSQL usando secrets.toml
conexion=st.connection(
    "postgresql",
    type="sql",
    connect_args={"sslmode": "require"}) 

with st.sidebar:
    st.title("Libro de Visitas")

    with st.form("formulario_visita"):
        email = st.text_input("Email:")
        comentario = st.text_area("Comentario:")

        resgistrar = st.form_submit_button("Registrar Visita")

    if resgistrar:
        email=email.strip()
        comentario=comentario.strip()
        if not email or not comentario:
            st.warning("Por favor, complete todos los campos")
        else:
            try:
                with conexion.session as sesion:
                    sesion.execute(
                        text("""
                        INSERT INTO people (email, comentarios)
                        VALUES (:email, :comentario)"""),
                    {"email": email, "comentario": comentario})
                    sesion.commit()
                st.success("Visita registrada correctamente")
            except SQLAlchemyError as e:
                st.error(f"Error al registrar la visita: {e}")
                        
 #Consulta de visitas registradas
def obtener_visitas():
    return conexion.query(
        """
        SELECT id, email, comentarios
        FROM people
        ORDER BY id DESC
        """,
        ttl=0,
    )
if "mostrar_visitas" not in st.session_state:
    st.session_state.mostrar_visitas = False

with st.sidebar:
    if st.button("Ver visitas"):
        st.session_state.mostrar_visitas = (
            not st.session_state.mostrar_visitas
        )

    if st.session_state.mostrar_visitas:
        try:
            visitas = obtener_visitas()
       
            if visitas.empty:
                st.info("No hay visitas registradas.")
            else:
                st.subheader("Visitas Registradas")
                for numero, (_,visita) in enumerate(visitas.iterrows(), start=1):
                    st.write(f"{numero}.{visita['comentarios']}")
                    st.caption(visita['email'])
        except SQLAlchemyError as e:
            st.error(f"Error al obtener las visitas: {e}")
