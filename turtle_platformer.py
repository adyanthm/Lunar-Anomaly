import arcade
import arcade.camera
import os
import random
import math
from typing import Optional, List

# Constants
SCREEN_WIDTH = 1000
SCREEN_HEIGHT = 650
SCREEN_TITLE = "Turtle Souls: Silksong Silk Edition"

# Scaling & Physics
CHARACTER_SCALING = 0.31
TILE_SCALING = 0.5
COIN_SCALING = 0.4
PLAYER_MOVEMENT_SPEED = 6
GRAVITY = 1.2
PLAYER_JUMP_SPEED = 22
PLAYER_DRAG = 0.15

# Camera Lerp
CAMERA_SPEED = 0.08 # Slightly slower for that heavy feel
DEATH_HEIGHT = -200

# Assets paths
BASE_PATH = r"c:\Users\adyan\Desktop\AdyApps\2dgames\turtlegame\assets"
SPRITES_PATH = os.path.join(BASE_PATH, "Sprites")
TILES_PATH = os.path.join(SPRITES_PATH, "Tiles", "Double")
CHARACTERS_PATH = os.path.join(SPRITES_PATH, "Characters", "Double")
BG_PATH = os.path.join(SPRITES_PATH, "Backgrounds", "Double")
SKY_IMG = os.path.join(BASE_PATH, "sky.png")

def load_texture_pair(filename):
    t1 = arcade.load_texture(filename)
    return [t1, t1.flip_horizontally()]

class Particle(arcade.Sprite):
    def __init__(self, x, y, dx, dy, lifetime=30):
        # Initialize without keywords to appease strict LSPs
        super().__init__()
        self.texture = arcade.make_soft_circle_texture(10, arcade.color.WHITE)
        self.center_x = x
        self.center_y = y
        self.dx = dx
        self.dy = dy
        self.lifetime = lifetime
        self.max_lifetime = lifetime
        self.alpha = 255
        self.scale = 0.4

    def update(self, delta_time: float = 1/60):
        self.center_x += self.dx
        self.center_y += self.dy
        self.lifetime -= 1
        self.alpha = int(255 * (self.lifetime / self.max_lifetime))
        if self.lifetime <= 0:
            self.remove_from_sprite_lists()

class PlayerCharacter(arcade.Sprite):
    def __init__(self):
        super().__init__()
        
        self.idle_texture_pair = load_texture_pair(os.path.join(CHARACTERS_PATH, "character_green_idle.png"))
        self.jump_texture_pair = load_texture_pair(os.path.join(CHARACTERS_PATH, "character_green_jump.png"))
        self.walk_textures = []
        for i in ["a", "b"]:
            self.walk_textures.append(load_texture_pair(os.path.join(CHARACTERS_PATH, f"character_green_walk_{i}.png")))
        
        self.texture = self.idle_texture_pair[0]
        self.scale = CHARACTER_SCALING
        self.cur_texture = 0
        self.character_face_direction = 0
        
        # Internal scale for squash/stretch
        self.base_scale_x = CHARACTER_SCALING
        self.base_scale_y = CHARACTER_SCALING
        self.scale_x = CHARACTER_SCALING
        self.scale_y = CHARACTER_SCALING

    def update_animation(self, delta_time: float = 1/60):
        if self.change_x < -0.1: self.character_face_direction = 1
        elif self.change_x > 0.1: self.character_face_direction = 0

        if self.change_y != 0:
            self.texture = self.jump_texture_pair[self.character_face_direction]
        elif abs(self.change_x) < 0.1:
            self.texture = self.idle_texture_pair[self.character_face_direction]
        else:
            self.cur_texture += 1
            frame = (self.cur_texture // 4) % len(self.walk_textures)
            self.texture = self.walk_textures[frame][self.character_face_direction]

        # Squash and stretch lerp
        self.scale_x = arcade.math.lerp(self.scale_x, self.base_scale_x, 0.15)
        self.scale_y = arcade.math.lerp(self.scale_y, self.base_scale_y, 0.15)

class MyGame(arcade.Window):
    def __init__(self):
        super().__init__(SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE, resizable=True)
        
        # SpriteLists
        self.wall_list: arcade.SpriteList = arcade.SpriteList(use_spatial_hash=True)
        self.bg_list_far: arcade.SpriteList = arcade.SpriteList()
        self.bg_list_mid: arcade.SpriteList = arcade.SpriteList()
        self.player_list: arcade.SpriteList = arcade.SpriteList()
        self.item_list: arcade.SpriteList = arcade.SpriteList()
        self.particle_list: arcade.SpriteList = arcade.SpriteList()
        
        self.player_sprite = PlayerCharacter()
        self.physics_engine: Optional[arcade.PhysicsEnginePlatformer] = None
        self.score = 0
        self.geos_text: Optional[arcade.Text] = None

        # Cameras
        self.camera = arcade.camera.Camera2D()
        self.bg_camera_far = arcade.camera.Camera2D()
        self.bg_camera_mid = arcade.camera.Camera2D()
        self.gui_camera = arcade.camera.Camera2D()
        
        self.bg_color = (10, 8, 18) # Deep void

    def setup(self):
        self.player_list.clear()
        self.wall_list.clear()
        self.item_list.clear()
        self.bg_list_far.clear()
        self.bg_list_mid.clear()
        self.particle_list.clear()

        # Set up player
        self.player_sprite = PlayerCharacter()
        self.player_sprite.center_x = 200
        self.player_sprite.center_y = 500
        self.player_list.append(self.player_sprite)

        self._setup_background()
        self._generate_map()

        self.physics_engine = arcade.PhysicsEnginePlatformer(
            self.player_sprite, gravity_constant=GRAVITY, walls=self.wall_list
        )

        # UI Text
        self.geos_text = arcade.Text(
            f"GEOS: {self.score}",
            30, SCREEN_HEIGHT - 50,
            arcade.color.PALE_GOLD,
            32,
            font_name=("Georgia", "serif"),
            bold=True,
            anchor_y="top"
        )

    def respawn(self):
        """Reset player to start without laggy setup."""
        self.player_sprite.center_x = 200
        self.player_sprite.center_y = 500
        self.player_sprite.change_x = 0
        self.player_sprite.change_y = 0
        
        # Snap camera instantly
        new_x = max(self.width/2, self.player_sprite.center_x)
        self.camera.position = (new_x, self.player_sprite.center_y)
        
        # Flash or particles here if we wanted, but keeping it smooth for now.
        self.spawn_dust(self.player_sprite.center_x, self.player_sprite.center_y, dy=5, count=20)

    def _setup_background(self):
        # Layer 1: Custom Sky
        s = arcade.Sprite(SKY_IMG)
        # Fit to window width
        s.width = SCREEN_WIDTH
        s.height = SCREEN_HEIGHT
        s.center_x = SCREEN_WIDTH / 2
        s.center_y = SCREEN_HEIGHT / 2
        self.bg_list_far.append(s)

        # Layer 2: Moving Clouds
        img_cloud = os.path.join(BG_PATH, "background_clouds.png")
        for i in range(-5, 25):
            s = arcade.Sprite(img_cloud, 1.5)
            s.center_x = i * (s.width - 10)
            s.bottom = random.randint(300, 500)
            s.alpha = 150
            # Custom attribute for speed
            s.velocity = (random.uniform(0.2, 0.6), 0)
            self.bg_list_mid.append(s)

    def _generate_map(self):
        map_width = 300
        chunk_size = 6
        
        purple_main = os.path.join(TILES_PATH, "terrain_purple_block.png")
        purple_top = os.path.join(TILES_PATH, "terrain_purple_block_top.png")
        purple_top_left = os.path.join(TILES_PATH, "terrain_purple_block_top_left.png")
        purple_top_right = os.path.join(TILES_PATH, "terrain_purple_block_top_right.png")
        purple_center = os.path.join(TILES_PATH, "terrain_purple_block_center.png")
        purple_left = os.path.join(TILES_PATH, "terrain_purple_block_left.png")
        purple_right = os.path.join(TILES_PATH, "terrain_purple_block_right.png")
        
        coin_img = os.path.join(TILES_PATH, "coin_gold.png")
        tile_width = 128 * TILE_SCALING
        
        random.seed(123)
        
        # 1. Pre-calculate heights with progressive difficulty
        heights = []
        h = 4
        for x in range(map_width):
            progress = x / map_width
            
            # Difficulty scales over x
            gap_threshold = 0.02 + (0.18 * progress) # Gaps become more frequent
            h_var = int(1 + (3 * progress)) # Heights vary more wildly
            
            if x % 7 == 0:
                h = max(1, min(9, h + random.randint(-h_var, h_var)))
            
            # Create gaps (represented by -1)
            if random.random() < gap_threshold and x > 10:
                heights.append(-1)
            else:
                heights.append(h)

        # 2. Place ground tiles based on neighbors
        for x in range(map_width):
            h_curr = heights[x]
            if h_curr == -1: # It's a gap!
                continue
                
            h_prev = heights[x-1] if x > 0 else -1
            h_next = heights[x+1] if x < map_width - 1 else -1
            
            # Treat gaps as very low for texture selection
            hp_comp = h_prev if h_prev != -1 else -10
            hn_comp = h_next if h_next != -1 else -10

            for y in range(-3, h_curr + 1):
                img = None
                
                if y == h_curr:
                    # Top-most layer
                    if h_curr > hp_comp: img = purple_top_left
                    elif h_curr > hn_comp: img = purple_top_right
                    else: img = purple_top
                else:
                    # Sub-surface layers
                    if x == 0 or y > hp_comp: img = purple_left
                    elif x == map_width - 1 or y > hn_comp: img = purple_right
                    else: img = purple_center
                
                if img:
                    wall = arcade.Sprite(img, TILE_SCALING)
                    wall.center_x = x * tile_width
                    wall.center_y = y * tile_width + (tile_width / 2)
                    self.wall_list.append(wall)

            # Parkour / Floating chunks (Slightly rarer as difficulty increases)
            if x % 12 == 6 and random.random() > (x/map_width * 0.4):
                 p_y = h_curr + 4
                 for i in range(2 + random.randint(0,2)):
                     pw = arcade.Sprite(purple_main, TILE_SCALING)
                     pw.center_x = (x + i) * tile_width
                     pw.center_y = p_y * tile_width
                     self.wall_list.append(pw)
                     if i == 1:
                         coin = arcade.Sprite(coin_img, COIN_SCALING)
                         coin.center_x = pw.center_x
                         coin.center_y = pw.center_y + 50
                         self.item_list.append(coin)

    def spawn_dust(self, x, y, dy=2, count=5):
        for _ in range(count):
            p = Particle(x, y, random.uniform(-1.5, 1.5), random.uniform(0, dy), lifetime=random.randint(20, 40))
            self.particle_list.append(p)

    def on_draw(self):
        self.clear()
        
        # 1. Far Parallax (Fixed to screen/fit to window)
        self.gui_camera.use()
        self.bg_list_far.draw()
        
        # 2. Mid Parallax
        self.bg_camera_mid.use()
        self.bg_list_mid.draw()
        
        # 3. Game Layer
        self.camera.use()
        self.wall_list.draw()
        
        # Glow for objects using arcade's drawing functions
        for coin in self.item_list:
            # Draw glow circle behind
            arcade.draw_circle_filled(coin.center_x, coin.center_y, 20, (255, 200, 0, 40))
        
        self.item_list.draw()
        self.player_list.draw()
        self.particle_list.draw()
        
        # Lighting Overlay (Vignette)
        self.gui_camera.use()
        arcade.draw_lrbt_rectangle_filled(0, SCREEN_WIDTH, 0, SCREEN_HEIGHT, (0, 0, 0, 60))
        
        # Styled GEOS text
        if self.geos_text:
            # Subtle shadow for that premium feel
            self.geos_text.text = f"GEOS: {self.score}"
            self.geos_text.x = 32
            self.geos_text.y = SCREEN_HEIGHT - 52
            self.geos_text.color = (0, 0, 0, 150)
            self.geos_text.draw()
            
            self.geos_text.x = 30
            self.geos_text.y = SCREEN_HEIGHT - 50
            self.geos_text.color = arcade.color.PALE_GOLD
            self.geos_text.draw()

    def on_update(self, delta_time):
        if self.physics_engine:
            self.physics_engine.update()
        
        self.player_sprite.update_animation(delta_time)
        self.particle_list.update()
        
        # Camera Smoothing (Lerp)
        tx = self.player_sprite.center_x
        ty = self.player_sprite.center_y
        
        cx, cy = self.camera.position
        new_x = arcade.math.lerp(cx, tx, CAMERA_SPEED)
        new_y = arcade.math.lerp(cy, ty, CAMERA_SPEED)
        
        # Constraints
        if new_x < self.width/2: new_x = self.width/2
        
        self.camera.position = (new_x, new_y)
        
        # Cloud movement
        for cloud in self.bg_list_mid:
            cloud.center_x += cloud.velocity[0]
            # Wrap clouds
            if cloud.left > self.player_sprite.center_x + 1500:
                cloud.right = self.player_sprite.center_x - 1500
            elif cloud.right < self.player_sprite.center_x - 1500:
                cloud.left = self.player_sprite.center_x + 1500

        # Parallax displacement logic
        self.bg_camera_far.position = (new_x * 0.1, new_y * 0.05)
        self.bg_camera_mid.position = (new_x * 0.4, new_y * 0.1)
        
        # Check collisions
        hits = arcade.check_for_collision_with_list(self.player_sprite, self.item_list)
        for h in hits:
            h.remove_from_sprite_lists()
            self.score += 1

        # Void check & Respawn
        if self.player_sprite.center_y < DEATH_HEIGHT:
            self.respawn()

    def on_key_press(self, key, modifiers):
        if key in [arcade.key.UP, arcade.key.W, arcade.key.SPACE]:
            if self.physics_engine and self.physics_engine.can_jump():
                self.player_sprite.change_y = PLAYER_JUMP_SPEED
                self.player_sprite.scale_y = CHARACTER_SCALING * 1.5
                self.player_sprite.scale_x = CHARACTER_SCALING * 0.7
                self.spawn_dust(self.player_sprite.center_x, self.player_sprite.bottom, count=15)
        elif key in [arcade.key.LEFT, arcade.key.A]:
            self.player_sprite.change_x = -PLAYER_MOVEMENT_SPEED
        elif key in [arcade.key.RIGHT, arcade.key.D]:
            self.player_sprite.change_x = PLAYER_MOVEMENT_SPEED

    def on_key_release(self, key, modifiers):
        if key in [arcade.key.LEFT, arcade.key.A, arcade.key.RIGHT, arcade.key.D]:
            self.player_sprite.change_x = 0

def main():
    game = MyGame()
    arcade.set_background_color((10, 5, 20))
    game.setup()
    arcade.run()

if __name__ == "__main__":
    main()
