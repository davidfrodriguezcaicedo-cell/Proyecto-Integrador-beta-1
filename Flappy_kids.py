import pygame
import random
import socket

# configurar socket UDP receptor (no bloqueante) ya se ha bloquedado varias veces
UDP_IP = "127.0.0.1"
UDP_PORT = 5005
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind((UDP_IP, UDP_PORT))
sock.setblocking(False)  

from Assets import *
pygame.mixer.init()
pygame.init()
label_Y = -200
speed_label_Y = 30
height = 720
width = 1280
clock = pygame.time.Clock()
FPs = 60
Game_over = False
gamerunning = False
BirdFLAPPING = False
FALLING = False
FLAPPYX = width/6 - 100
FLAPPYy = height/1.5 - 100
birdVelocityY = 0
Impulse = -10
GRAVITY = 1
ost.set_volume(0.2)
ost.play()
bg = pygame.transform.scale(bg, (width, height))
screen_size = (width,height )
screen = pygame.display.set_mode(screen_size)
FLAPPYBIRD = BirdBG1.get_rect(topleft=(FLAPPYX, FLAPPYy))

# ----- Pipes data structures -----
pipes = []  # cada pipe será dict: {'x':..., 'gap_y':..., 'passed': False}
PIPE_WIDTH = 120
PIPE_GAP = 200         # separación vertical entre top y bottom
PIPE_SPEED = 4         # velocidad a la izquierda en px/frame

# Timer-event para crear pipes cada X ms
PIPE_EVENT = pygame.USEREVENT + 1
SPAWN_INTERVAL_MS = 1500   # cada 1.5 s se crea un pipe
pygame.time.set_timer(PIPE_EVENT, SPAWN_INTERVAL_MS)

# función para crear un pipe (posicionar gap aleatorio)
def spawn_pipe():
    # gap_y es la coordenada y del borde superior del hueco
    min_gap_y = 100
    max_gap_y = height - 100 - PIPE_GAP
    gap_y = random.randint(min_gap_y, max_gap_y)
    pipe_x = width + 10  # empieza un poco fuera de la pantalla
    pipes.append({'x': pipe_x, 'gap_y': gap_y})
# version 1.4 :/ hp
# función para dibujar pipes usando sprites :)
def draw_pipes(surface):
    for p in pipes:
        x = int(p['x'])
        gap_y = int(p['gap_y'])
        # top: su bottom debe quedar en gap_y
        top_img = PipeTop
        top_rect = top_img.get_rect(midbottom=(x + PIPE_WIDTH // 2, gap_y))
        # bottom: su top debe quedar en gap_y + PIPE_GAP
        bottom_img = PipeBottom
        bottom_rect = bottom_img.get_rect(midtop=(x + PIPE_WIDTH // 2, gap_y + PIPE_GAP))
        surface.blit(top_img, top_rect.topleft)
        surface.blit(bottom_img, bottom_rect.topleft)

# función para actualizar (mover) pipes y limpiar off-screen porque si no se acumulan y consumen memoria y vuelva a dar error la prba
def update_pipes():
    for p in pipes:
        p['x'] -= PIPE_SPEED
    # eliminar pipes que ya están fuera de la pantalla (derecha -> izquierda)
    while pipes and pipes[0]['x'] < -PIPE_WIDTH - 20:
        pipes.pop(0)
# función para obtener el rectángulo del pájaro (para colisiones)
def get_bird_rect():
    bird_w, bird_h = BirdBG1.get_size()
    return pygame.Rect(int(FLAPPYX), int(FLAPPYy), bird_w, bird_h)

def check_collisions_rect():
    bird_rect = get_bird_rect()
    for p in pipes:  # pipes = lista con {'x':..., 'gap_y':...}
        x = int(p['x'])
        gap_y = int(p['gap_y'])
        # rect de la parte superior
        top_rect = PipeTop.get_rect(midbottom=(x + PIPE_WIDTH//2, gap_y))
        # rect de la parte inferior
        bottom_rect = PipeBottom.get_rect(midtop=(x + PIPE_WIDTH//2, gap_y + PIPE_GAP))
        # colisión con pipes
        if bird_rect.colliderect(top_rect) or bird_rect.colliderect(bottom_rect):
            die.play()
            return True
    # colisión con suelo o techo
    #esta monda falla si el suelo no es recto
while not Game_over:
    label_Y += speed_label_Y 
    
   
    if label_Y >= height/3 -100:
        label_Y = height/3 -100
        speed_label_Y = 0
    for event in pygame.event.get():
        if event.type == PIPE_EVENT:
            # solo generar pipes si el juego está corriendo
            if gamerunning:
                spawn_pipe()
        if event.type == pygame.QUIT:
            pygame.quit()
            exit()
        if event.type == pygame.MOUSEBUTTONDOWN:
            if not gamerunning and ButtonP.collidepoint(event.pos):
                click.play()
                print("click")
                gamerunning = True
           
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_SPACE:
               if gamerunning:
                  BirdFLAPPING = True
                  birdVelocityY = Impulse
                  jump.play()
                  print("jump")
    try:
        data, addr = sock.recvfrom(1024)
        if data == b"JUMP":
            birdVelocityY = Impulse-4
            BirdFLAPPING = True
            GRAVITY = 0.5
            jump.play()
            print("Jump via MediaPipe (UDP)")
    except BlockingIOError:
        pass
    #logica              
    if BirdFLAPPING:
        birdVelocityY += GRAVITY
        FLAPPYy += birdVelocityY             
    if FLAPPYy >= height -  70:
        FLAPPYy = height / 1.5 - 100
        BirdFLAPPING = False
        birdVelocityY = 0
        die.play()
        pipes.clear()
        gamerunning = False
    
    #dibujar
    screen.blit(bg, (0, 0))
    
    if not gamerunning:
         LABEL = screen.blit(Label, (width/2 - 200, label_Y  ))
         ButtonP = screen.blit(ButtonPlay, (width/2 - 100, height/2 + 50))
    if gamerunning: 
        update_pipes()
        if check_collisions_rect():
         print("Game Over")
         gamerunning = False
         pipes.clear()
        if not BirdFLAPPING:
            INSTRUCCTIONS = screen.blit(Instructions, (width/6 - 100, height/1.5 - 100))
        else:
             FLAPPYBIRD = screen.blit(BirdBG1, (FLAPPYX, FLAPPYy))
            
    draw_pipes(screen)
    
    pygame.display.flip()
    
   
    #dibujar
    clock.tick(FPs)

ost.stop
pygame.quit()        
#gay el que lo lea