
export type Autor = "chatbot" | "usuario";


export type BotMessageError = {
    userMessage: UserMessage,
};

export type BotMessage = {
    autor: "chatbot",
    hora: Date,
    contenido: string,
    error?: BotMessageError,
};

export type UserMessage = {
    autor: "usuario",
    hora: Date,
    contenido: string,
    error?: undefined,
};

export type Message = BotMessage | UserMessage;

export type MessageType = "mensaje" | "cargando" | "error";
