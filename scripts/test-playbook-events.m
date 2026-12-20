// 使用进程内通知中心，绝不向系统广播解锁或唤醒。
#define main playbook_listener_main
#import "playbook-events.m"
#undef main

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        if (argc != 4) return 2;
        NSNotificationCenter *wake = [NSNotificationCenter new];
        NSNotificationCenter *unlock = [NSNotificationCenter new];
        NSMutableArray *listeners = [NSMutableArray array];
        for (int index = 1; index <= 3; ++index) {
            PlaybookEvents *events = [PlaybookEvents new];
            events.command = [NSString stringWithUTF8String:argv[index]];
            [listeners addObject:events];
            [events observeWake:wake unlock:unlock];
            // 每个实例只接收各自测试需要的事件。
            if (index == 1) [unlock removeObserver:events];
            if (index == 2) [wake removeObserver:events];
        }
        [wake postNotificationName:NSWorkspaceDidWakeNotification object:nil];
        [unlock postNotificationName:@"com.apple.screenIsUnlocked" object:nil];
        [unlock postNotificationName:@"com.apple.screenIsUnlocked" object:nil];
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 6 * NSEC_PER_SEC), dispatch_get_main_queue(), ^{
            exit(listeners.count == 3 ? 0 : 1);
        });
        dispatch_main();
    }
}
