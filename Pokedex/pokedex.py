import sys
import requests
from PyQt5.QtWidgets import QApplication,QWidget,QLabel,QPushButton,QVBoxLayout,QLineEdit
from PyQt5.QtGui import QIcon,QPixmap
from PyQt5.QtCore import Qt,QThread,pyqtSignal,QObject

class PokeWorker(QObject):
    """Worker thread for fetching data"""
    success = pyqtSignal(dict)
    error =pyqtSignal(str)
    finished =pyqtSignal()
    def __init__(self,pokemon):
        super().__init__()
        self.pokemon = pokemon

    def run(self):
        try:

            ##1 fetching pokemon data
            poke_url=f"https://pokeapi.co/api/v2/pokemon/{self.pokemon}"
            response = requests.get(poke_url, timeout=10)
            # This will raise an HTTPError for bad responses (4xx or 5xx)
            response.raise_for_status()
            data = response.json()

            ##2 fetching species data
            species_url = data['species']['url']
            species_response = requests.get(species_url, timeout=10)
            species_response.raise_for_status()
            species_data = species_response.json()

            description = "Description not found."
            for entry in species_data['flavor_text_entries']:
                if entry['language']['name'] == 'en':
                    description = entry['flavor_text'].replace('\n', ' ').replace('\f', ' ').replace('POKéMON','pokemon')
                    break

            ##3fetching sprite
            sprite_url=f"{data['sprites']['front_default']}"
            sprite_data=None
            if sprite_url:
                sprite_res=requests.get(sprite_url)
                sprite_res.raise_for_status()
                sprite_data=sprite_res.content

            final_data={'name': data['name'].capitalize(),
                'id': data['id'],
                'height': data['height'],
                'weight': data['weight'],
                'types': ", ".join([t['type']['name'] for t in data['types']]),
                'description': description,
                'sprite': sprite_data,
                 'species_url': species_url,
                  'varieties':species_data['varieties'] }
            self.success.emit(final_data)

        except requests.exceptions.HTTPError as http_error:
            # The most common error is 404 Not Found.
            if http_error.response.status_code == 404:
                msg = f"Not Found:\nPokemon '{self.pokemon}' not found."
            else:
                msg = f"HTTP Error:\n{http_error}"
            self.error.emit(msg)
        except requests.exceptions.ConnectionError:
            self.error.emit("Connection Error:\nCheck your internet connection.")
        except requests.exceptions.Timeout:
            self.error.emit("Timeout Error:\nThe request timed out.")
        except requests.exceptions.RequestException as req_err:
            self.error.emit(f"Request Error:\n{req_err}")
        finally:
            self.finished.emit()
    
class EvolutionWorker(QObject):
    """"Evolution worker fetching data"""
    success=pyqtSignal(list)
    error = pyqtSignal(str)
    finished = pyqtSignal()


    def __init__(self,species_url):
        super().__init__()
        self.species_url=species_url

    def run(self):
            #species data
            try:
               
                
                species_response = requests.get(self.species_url, timeout=10)
                species_response.raise_for_status()
                species_data = species_response.json()
                #evolution chain
                evo_url=species_data['evolution_chain']['url']
                evo_res=requests.get(evo_url,timeout=10)
                evo_res.raise_for_status()
                evo_data=evo_res.json()
                #parsing the evolutionary chain
                chain=[]
                current=evo_data['chain']
                while current:
                    chain.append(current['species']['name'])
                    if current['evolves_to']:
                        current = current['evolves_to'][0]
                    else:
                        current = None
                
                self.success.emit(chain)
            except requests.exceptions.RequestException as e:
                self.error.emit(f"Could not load evolution chain: {e}")
            finally:
                self.finished.emit()

class MegaWorker(QObject):
    success = pyqtSignal(list) 
    error = pyqtSignal(str)
    finished = pyqtSignal()

    def __init__(self, varieties):
        super().__init__()
        self.varieties = varieties

    def run(self):
        try:
            mega_forms = []
            for form in self.varieties:
                if "mega" in form['pokemon']['name']:
                    mega_forms.append({
                        'name': form['pokemon']['name'],
                        'url': form['pokemon']['url']
                    })
            self.success.emit(mega_forms)
        except Exception as e:
            self.error.emit(f"Error parsing Mega forms: {e}")
        finally:
            self.finished.emit()

class Pokedex(QWidget):
    def __init__(self):
        super().__init__()
        self.current_poke_data= None
        self.worker = None
        self.thread1 = None
        self.initUI()

    def initUI(self):
        self.setGeometry(600,300,400,400)
        self.setWindowTitle("Pokedex")
        self.setWindowIcon(QIcon("D:/python/Apps/Pokedex/pokemonlogo.png"))
        
        # --- Create all widgets ---
        # Search View Widgets
        self.search_container = QWidget()
        self.poke_input = QLineEdit()
        self.getPokemon = QPushButton("Search Pokémon")
        self.load = QLabel("Loading.....")

        # Details View Widgets
        self.results_container = QWidget()
        self.poke_name, self.poke_image, self.poke_id,self.poke_weight,self.poke_height,self.poke_type,self.poke_description = QLabel(), QLabel(), QLabel(), QLabel(),QLabel(),QLabel(),QLabel()
        self.evolution_chain = QPushButton("Show Evolution Chain")
        self.mega_evolutions_button = QPushButton("Show Mega Evolutions")

        # Evolution View Widgets
        self.evolution_container = QWidget()
        self.evolution_label = QLabel("Evolution Chain")
        self.evolution_buttons_layout = QVBoxLayout()
        self.back_button = QPushButton("Back to Details")
        
        # Mega View Widgets
        self.mega_container = QWidget()
        self.mega_label = QLabel("Mega Evolutions")
        self.mega_buttons_layout = QVBoxLayout()
        self.back_button_mega = QPushButton("Back to Details")

        # --- Configure Layouts ---
        self.main_layout = QVBoxLayout(self)

        # NEW: Search layout is now in its own container
        search_layout = QVBoxLayout(self.search_container)
        search_layout.addStretch()
        search_layout.addWidget(self.poke_input)
        search_layout.addWidget(self.getPokemon)
        search_layout.addWidget(self.load)
        search_layout.addStretch()

        # Details Layout
        details_layout = QVBoxLayout(self.results_container)
        details_layout.addWidget(self.poke_name)
        details_layout.addWidget(self.poke_image)
        details_layout.addWidget(self.poke_id)
        details_layout.addWidget(self.poke_weight)
        details_layout.addWidget(self.poke_height)
        details_layout.addWidget(self.poke_type)
        details_layout.addWidget(self.poke_description)
        details_layout.addStretch
        details_layout.addWidget(self.evolution_chain)
        details_layout.addWidget(self.mega_evolutions_button)
        self.poke_description.setWordWrap(True)
        
        # Evolution Layout
        evo_layout = QVBoxLayout(self.evolution_container)
        evo_layout.addStretch()
        evo_layout.addWidget(self.evolution_label)
        evo_layout.addLayout(self.evolution_buttons_layout)
        evo_layout.addStretch()
        evo_layout.addWidget(self.back_button)

        # Mega Layout
        mega_layout = QVBoxLayout(self.mega_container)
        mega_layout.addStretch()
        mega_layout.addWidget(self.mega_label)
        mega_layout.addLayout(self.mega_buttons_layout)
        mega_layout.addStretch()
        mega_layout.addWidget(self.back_button_mega)

        # Add all containers to the main layout
        self.main_layout.addWidget(self.search_container)
        self.main_layout.addWidget(self.results_container)
        self.main_layout.addWidget(self.evolution_container)
        self.main_layout.addWidget(self.mega_container)
        self.main_layout.addStretch()
        
        # Start in the search view
        self.show_search_view()

        # --- Connections ---
        self.getPokemon.clicked.connect(self.get_pokemon)
        self.poke_input.returnPressed.connect(self.get_pokemon)
        self.evolution_chain.clicked.connect(self.get_evo)
        self.mega_evolutions_button.clicked.connect(self.get_mega)
        self.back_button.clicked.connect(self.show_details_view)
        self.back_button_mega.clicked.connect(self.show_details_view)

        ##Alignment
        self.load.setAlignment(Qt.AlignCenter)
        self.poke_name.setAlignment(Qt.AlignCenter)
        self.poke_weight.setAlignment(Qt.AlignCenter)
        self.poke_height.setAlignment(Qt.AlignCenter)
        self.poke_type.setAlignment(Qt.AlignCenter)
        self.poke_image.setAlignment(Qt.AlignCenter)
        self.poke_description.setAlignment(Qt.AlignCenter)
        self.poke_id.setAlignment(Qt.AlignCenter)

        #Object naming for CSS
        
        self.load.setObjectName("L")
        self.poke_input.setObjectName("PI")
        self.getPokemon.setObjectName("GP")
        self.poke_name.setObjectName("PN")
        self.poke_id.setObjectName("PID")
        self.poke_image.setObjectName("PS")
        self.poke_weight.setObjectName("PW")
        self.poke_height.setObjectName("PH")
        self.poke_type.setObjectName("PT")
        self.poke_description.setObjectName("PD")
        self.evolution_chain.setObjectName("PE")
        self.back_button.setObjectName("BB")
        self.evolution_label.setObjectName("EL")
        self.mega_evolutions_button.setObjectName("ME")
        self.back_button_mega.setObjectName("BB")
        self.mega_label.setObjectName("ML")
        
        #CSS
        self.setStyleSheet("""
            Pokedex { background-color: #c0392b; }
            QWidget { font-family: 'Segoe UI', sans-serif; color: white; font-size: 14px; }
            QLabel { background-color: transparent;}
            QLabel#poke_name { font-size: 24px; font-weight: bold; }
            QLineEdit {
                padding: 8px; border: 1px solid #ccc; border-radius: 4px;
                font-size: 16px; color: #333; background-color: white;
            }              QLabel#PN{
                           font-family: calibri;
                           font-size: 40px
                           }
                           QLabel#L{
                           font-family: calibri;
                           font-size:30px}
                           QLineEdit#PI{
                           font-family: calibri;
                           font-size: 30px}
                            QLabel,QPushbutton{
                           font-family: calibri;
                           }QLabel#PID{
                           font-family: calibri;
                           font-size:30px;}
                           QLabel#PS{
                           border: 4px;}
                           QLabel#PW{
                           font-family: calibri;
                           font-size: 30px;}
                           QLabel#PH{
                           font-family: calibri;
                           font-size: 30px;}
                           QLabel#PT{
                           font-family: calibri;
                           font-size: 30px;}
                           QLabel#PD{
                           font-family: calibri;
                           font-size:20px;}
                           QLabel#EL{
                           font-family: calibri;
                           font-size: 40px}
                           QLabel#ML{
                           font-family: calibri;
                           font-size: 40px}
            QPushButton {
                padding: 5px; border: none; border-radius: 4px;
                background-color: black; color: white; font-size: 25px; margin-top: 2px;
            }
            QPushButton:hover { background-color: #33322e; }
        """)
        


    def get_pokemon(self,name= None):
        pokemon1 = name if isinstance(name, str) else self.poke_input.text().lower()
        
        
        self.show_search_view()
        self.getPokemon.setEnabled(False)
        self.load.show()
        self.load.setText("Loading....")
        
        self.worker=PokeWorker(pokemon1)
        self.thread1=QThread()
        self.worker.moveToThread(self.thread1)

        self.worker.success.connect(self.display_pokedex)
        self.worker.error.connect(self.display_err)

        self.thread1.started.connect(self.worker.run)
        self.worker.finished.connect(self.thread1.quit)

        self.worker.finished.connect(self.worker.deleteLater)
        self.thread1.finished.connect(self.thread1.deleteLater)
        self.thread1.finished.connect(lambda: self.getPokemon.setEnabled(True))
        
        self.thread1.start()

    def get_evo(self):
        if not self.current_poke_data: return
        self.show_search_view()
        self.load.show()
        self.evolution_chain.setEnabled(False)
        specie_url=self.current_poke_data['species_url']
        self.worker2=EvolutionWorker(specie_url)
        self.thread2=QThread()
        self.worker2.moveToThread(self.thread2)

        self.worker2.success.connect(self.display_evo)
        self.worker2.error.connect(self.display_err)

        self.thread2.started.connect(self.worker2.run)
        self.worker2.finished.connect(self.thread2.quit)

        self.worker2.finished.connect(self.worker2.deleteLater)
        self.thread2.finished.connect(self.thread2.deleteLater)
        self.thread2.finished.connect(lambda: self.evolution_chain.setEnabled(True))

        self.thread2.start()

    def get_mega(self):
        if not self.current_poke_data: return
        self.mega_evolutions_button.setEnabled(False)
        self.show_search_view()
        self.load.setText("Finding Mega Forms...")
        self.load.show()
        varieties = self.current_poke_data['varieties']
        self.mega_worker = MegaWorker(varieties)
        self.mega_thread = QThread()
        self.mega_worker.moveToThread(self.mega_thread)

        self.mega_worker.success.connect(self.display_mega)
        self.mega_worker.error.connect(self.display_err)

        self.mega_thread.started.connect(self.mega_worker.run)
        self.mega_worker.finished.connect(self.mega_thread.quit)

        self.mega_worker.finished.connect(self.mega_worker.deleteLater)
        self.mega_thread.finished.connect(self.mega_thread.deleteLater)
        self.mega_thread.finished.connect(lambda: self.mega_evolutions_button.setEnabled(True))

        self.mega_thread.start()



    def display_err(self,msg):
        self.show_search_view()
        self.load.setText(msg)
        self.evolution_chain.setText(msg)
        

    def display_pokedex(self,data):
        self.current_poke_data=data
        self.poke_name.setText(f"Name: {data['name'].capitalize()}")
        if data['sprite']:
                pixmap=QPixmap()
                pixmap.loadFromData(data['sprite'])
                pixmap=pixmap.scaled(250,250,Qt.KeepAspectRatio,Qt.SmoothTransformation)
                self.poke_image.setPixmap(pixmap)
        else:
                self.poke_image.setText("Image not found")
        self.poke_id.setText(f"Pokemon #ID: {data['id']}")
        self.poke_weight.setText(f"Weight: {data['weight']}")
        self.poke_height.setText(f"Height: {data['height']}")
        self.poke_type.setText(f"Types: {data['types']}")
        self.poke_description.setText(f"{data['description']}")
        has_mags=any("mega" in form['pokemon']['name'] for form in data['varieties'])
        self.mega_evolutions_button.setVisible(has_mags)
        self.show_details_view()
        
    def display_evo(self,poke_list):
        #removing older buttons
        for i in reversed(range(self.evolution_buttons_layout.count())):
            self.evolution_buttons_layout.itemAt(i).widget().setParent(None)
        
        for name in poke_list:
            button=QPushButton(name.capitalize())
            button.clicked.connect(lambda checked,n=name: self.search_button(n))
            self.evolution_buttons_layout.addWidget(button)
            button.setObjectName("EB")
        
        self.show_evolution_view()

    def search_button(self,name):
        self.poke_input.setText(name)
        self.load.show()
        self.get_pokemon()

    def display_mega(self,mega_forms):
        for i in reversed(range(self.mega_buttons_layout.count())):
            self.mega_buttons_layout.itemAt(i).widget().setParent(None)
        
        for name in mega_forms:
            button=QPushButton(name['name'].replace('-'," ").title())
            self.mega_buttons_layout.addWidget(button)
            button.clicked.connect(lambda checked,n=name['name']: self.search_button(n))
            button.setObjectName("ME")

        self.show_mega_view()
        

    def show_search_view(self):
        self.search_container.show()
        self.results_container.hide()
        self.evolution_container.hide()
        self.mega_container.hide()
        self.load.hide()
        

    def show_details_view(self):
        self.search_container.show()
        self.results_container.show()
        self.evolution_container.hide()
        self.mega_container.hide()
        self.load.hide()

    def show_evolution_view(self):
        self.search_container.hide()
        self.results_container.hide()
        self.evolution_container.show()
        self.mega_container.hide()

    def show_mega_view(self):
        self.search_container.hide()
        self.results_container.hide()
        self.evolution_container.hide()
        self.mega_container.show()


if __name__ =="__main__":
    app=QApplication(sys.argv)
    pokedex=Pokedex()
    pokedex.show()
    sys.exit(app.exec_())